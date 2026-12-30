#!/bin/bash
# Puts AutoCare 360 on AWS, or updates it. Run in AWS CloudShell:
#   bash autocare-360/deploy/deploy.sh you@example.com
# Later updates need no email address.
set -euo pipefail
cd "$(dirname "$0")"
STACK=autocare-360
REGION=${AWS_REGION:?Run this in AWS CloudShell}
ACCOUNT=$(aws sts get-caller-identity --query Account --output text)
BUCKET=autocare-code-$ACCOUNT-$REGION
KEY=app-$(sha256sum app.zip | cut -c1-16).zip   # a new name makes Lambda load the new code

PARAMS=(CodeBucket="$BUCKET" CodeKey="$KEY")
if aws cloudformation describe-stacks --stack-name $STACK >/dev/null 2>&1; then
  [ $# -eq 0 ] || PARAMS+=(SenderEmail="$1")
else
  [ $# -eq 1 ] || { echo "Add your email address: bash deploy.sh you@example.com"; exit 1; }
  # Made once here and never shown. Later deployments keep the same value.
  PARAMS+=(SenderEmail="$1" JwtSecret="$(openssl rand -hex 32)")
fi

echo "Account $ACCOUNT, region $REGION"
aws s3api head-bucket --bucket "$BUCKET" >/dev/null 2>&1 || aws s3 mb "s3://$BUCKET" >/dev/null
aws s3 cp app.zip "s3://$BUCKET/$KEY" --only-show-errors
aws cloudformation deploy --stack-name $STACK --template-file template.yaml \
  --capabilities CAPABILITY_IAM --no-fail-on-empty-changeset --parameter-overrides "${PARAMS[@]}"
URL=$(aws cloudformation describe-stacks --stack-name $STACK --query "Stacks[0].Outputs[0].OutputValue" --output text)
echo; echo "Checking the live app..."
curl -fsS --retry 5 --retry-all-errors "$URL/api/health"
echo; echo "Your app is live: $URL"
