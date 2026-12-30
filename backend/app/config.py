"""Settings, read once from environment variables."""

import os

MOCK = os.getenv("APP_MODE", "mock") != "aws"
REGION = os.getenv("AWS_REGION", "us-east-1")
TABLE_PREFIX = os.getenv("TABLE_PREFIX", "autocare-")
SQS_QUEUE = os.getenv("SQS_QUEUE", "autocare-receipts")
CORS_ORIGINS = os.getenv("CORS_ORIGINS", "http://localhost:3000").split(",")

if MOCK:
    JWT_SECRET = "local-mock-mode-only-secret-not-for-deployment"
    S3_BUCKET = "autocare-mock"
    SES_SENDER = "autocare@example.com"
else:
    # Fail at start-up rather than run in the cloud with a missing setting.
    JWT_SECRET = os.environ["JWT_SECRET"]
    S3_BUCKET = os.environ["S3_BUCKET"]
    SES_SENDER = os.environ["SES_SENDER"]
