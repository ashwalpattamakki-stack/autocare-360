"""AWS clients and the resources the app needs.

In mock mode, moto intercepts every boto3 call, so the same code runs without
an AWS account. Mock data lives in memory and is lost when the server stops.
"""

import boto3
from botocore.exceptions import ClientError

from . import config

if config.MOCK:
    from moto import mock_aws

    mock_aws().start()

dynamodb = boto3.resource("dynamodb", region_name=config.REGION)
s3 = boto3.client("s3", region_name=config.REGION)
sqs = boto3.client("sqs", region_name=config.REGION)
ses = boto3.client("ses", region_name=config.REGION)
sns = boto3.client("sns", region_name=config.REGION)

# Table name -> attributes that need a Global Secondary Index.
TABLES = {
    "users": [],
    "vehicles": ["owner_id"],
    "services": ["vehicle_id"],
    "mileage": ["vehicle_id"],
    "fuel": ["vehicle_id"],
    "expenses": ["vehicle_id"],
    "documents": ["vehicle_id"],
    "garages": [],
    "bookings": ["owner_id", "garage_id", "vehicle_id"],
    "jobs": ["garage_id"],
    "reviews": ["garage_id"],
    "recalls": [],
    "notifications": ["user_id"],
}


def create_resources() -> None:
    """Create tables, bucket, queue and topic. Safe to run more than once."""
    existing = {t.name for t in dynamodb.tables.all()}
    for name, indexes in TABLES.items():
        if config.TABLE_PREFIX + name in existing:
            continue
        spec = {
            "TableName": config.TABLE_PREFIX + name,
            "BillingMode": "PAY_PER_REQUEST",
            "KeySchema": [{"AttributeName": "id", "KeyType": "HASH"}],
            "AttributeDefinitions": [
                {"AttributeName": a, "AttributeType": "S"} for a in ["id", *indexes]
            ],
        }
        if indexes:
            spec["GlobalSecondaryIndexes"] = [
                {
                    "IndexName": f"{a}-index",
                    "KeySchema": [{"AttributeName": a, "KeyType": "HASH"}],
                    "Projection": {"ProjectionType": "ALL"},
                }
                for a in indexes
            ]
        dynamodb.create_table(**spec).wait_until_exists()

    bucket = {"Bucket": config.S3_BUCKET}
    if config.REGION != "us-east-1":
        bucket["CreateBucketConfiguration"] = {"LocationConstraint": config.REGION}
    try:
        s3.create_bucket(**bucket)
    except ClientError as error:
        if error.response["Error"]["Code"] != "BucketAlreadyOwnedByYou":
            raise
    s3.put_public_access_block(
        Bucket=config.S3_BUCKET,
        PublicAccessBlockConfiguration={
            "BlockPublicAcls": True, "IgnorePublicAcls": True,
            "BlockPublicPolicy": True, "RestrictPublicBuckets": True,
        },
    )
    sqs.create_queue(QueueName=config.SQS_QUEUE, Attributes={"VisibilityTimeout": "120"})
    sns.create_topic(Name=config.SNS_TOPIC.rsplit(":", 1)[-1])
    if config.MOCK:
        ses.verify_email_identity(EmailAddress=config.SES_SENDER)


def queue_url() -> str:
    return sqs.get_queue_url(QueueName=config.SQS_QUEUE)["QueueUrl"]
