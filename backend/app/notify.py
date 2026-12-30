"""In-app notifications, each also sent by email through SES."""

import logging

from botocore.exceptions import ClientError

from . import aws, config
from .repository import notifications, users

log = logging.getLogger(__name__)


def notify(user_id: str, title: str, body: str, key: str | None = None) -> bool:
    """Notify a user. With a key, the same message is only ever sent once."""
    if not notifications.create(
        {"user_id": user_id, "title": title, "body": body, "read": False}, id=key
    ):
        return False
    user = users.get(user_id)
    if user:
        _email(user["email"], title, body)
    return True


def _email(to: str, subject: str, body: str) -> None:
    try:
        aws.ses.send_email(
            Source=config.SES_SENDER,
            Destination={"ToAddresses": [to]},
            Message={"Subject": {"Data": subject}, "Body": {"Text": {"Data": body}}},
        )
    except ClientError:
        # SES sandbox accounts reject unverified addresses. The in-app
        # notification is already saved, so the user's action still succeeds.
        log.exception("Email could not be sent")
