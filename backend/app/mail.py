"""Outgoing messages: user emails through SQS and SES, admin alerts through SNS.

Emails are queued so a slow or failing mail service never holds up a request.
emails_handler is the Lambda function that SQS triggers to send them.
"""

import json
import logging

from botocore.exceptions import ClientError

from . import aws, config

log = logging.getLogger(__name__)
log.setLevel(logging.INFO)  # Lambda hides INFO messages by default

# Retrying can't fix these. The usual cause is an unverified address in the SES sandbox.
_PERMANENT = {"MessageRejected", "MailFromDomainNotVerifiedException"}


def queue_email(to: str, subject: str, body: str) -> None:
    try:
        aws.sqs.send_message(
            QueueUrl=aws.queue_url(),
            MessageBody=json.dumps({"to": to, "subject": subject, "body": body}),
        )
    except ClientError:
        # The in-app notification is already saved, so the user's action still succeeds.
        log.exception("Email could not be queued")
        return
    if config.MOCK:
        _drain_queue()


def emails_handler(event: dict, context=None) -> None:
    """Send queued emails. Raising an error makes SQS retry, then use the failed-email queue."""
    for record in event["Records"]:
        message = json.loads(record["body"])
        try:
            aws.ses.send_email(
                Source=config.SES_SENDER,
                Destination={"ToAddresses": [message["to"]]},
                Message={
                    "Subject": {"Data": message["subject"]},
                    "Body": {"Text": {"Data": message["body"]}},
                },
            )
            log.info("Email sent")
        except ClientError as error:
            if error.response["Error"]["Code"] not in _PERMANENT:
                raise
            log.exception("Email rejected")


def alert_admins(subject: str, body: str) -> None:
    """Publish to the SNS topic. Everyone subscribed to it gets the message."""
    try:
        aws.sns.publish(TopicArn=config.SNS_TOPIC, Subject=subject, Message=body)
    except ClientError:
        log.exception("Admin alert could not be sent")


def _drain_queue() -> None:
    """Mock mode only: do what the SQS trigger does in AWS."""
    url = aws.queue_url()
    while messages := aws.sqs.receive_message(QueueUrl=url).get("Messages"):
        emails_handler({"Records": [{"body": m["Body"]} for m in messages]})
        for message in messages:
            aws.sqs.delete_message(QueueUrl=url, ReceiptHandle=message["ReceiptHandle"])
