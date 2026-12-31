#!/bin/bash
# Lets GitHub Actions deploy new code without storing AWS keys. Run once in CloudShell:
#   bash setup-github.sh OWNER/REPO
# The role can only update this app's code. Changes to template.yaml that add or
# change other AWS resources still need deploy.sh to be run in CloudShell.
set -euo pipefail
[ $# -eq 1 ] || { echo "Add the repository, such as owner/repo"; exit 1; }
REGION=${AWS_REGION:?Run this in AWS CloudShell}
ACCOUNT=$(aws sts get-caller-identity --query Account --output text)
HOST=token.actions.githubusercontent.com
PROVIDER=arn:aws:iam::$ACCOUNT:oidc-provider/$HOST
ROLE=autocare-360-github

# Repositories created after 15 July 2026 identify themselves by name and number.
SUBJECT=$(curl -fsS "https://api.github.com/repos/$1" | python3 -c '
import json, sys
r = json.load(sys.stdin)
o = r["owner"]
print("repo:%s@%s/%s@%s:ref:refs/heads/main" % (o["login"], o["id"], r["name"], r["id"]))')

aws iam get-open-id-connect-provider --open-id-connect-provider-arn "$PROVIDER" >/dev/null 2>&1 ||
  aws iam create-open-id-connect-provider --url "https://$HOST" --client-id-list sts.amazonaws.com >/dev/null

TRUST=$(cat <<JSON
{"Version": "2012-10-17", "Statement": [{
  "Effect": "Allow",
  "Principal": {"Federated": "$PROVIDER"},
  "Action": "sts:AssumeRoleWithWebIdentity",
  "Condition": {"StringEquals": {"$HOST:aud": "sts.amazonaws.com", "$HOST:sub": "$SUBJECT"}}}]}
JSON
)
POLICY=$(cat <<JSON
{"Version": "2012-10-17", "Statement": [
  {"Effect": "Allow", "Action": "cloudformation:GetTemplateSummary", "Resource": "*"},
  {"Effect": "Allow",
   "Action": ["cloudformation:DescribeStacks", "cloudformation:DescribeStackEvents", "cloudformation:GetTemplate",
              "cloudformation:CreateChangeSet", "cloudformation:DescribeChangeSet",
              "cloudformation:ExecuteChangeSet", "cloudformation:DeleteChangeSet"],
   "Resource": "arn:aws:cloudformation:$REGION:$ACCOUNT:stack/autocare-360/*"},
  {"Effect": "Allow", "Action": "s3:ListBucket", "Resource": "arn:aws:s3:::autocare-code-$ACCOUNT-$REGION"},
  {"Effect": "Allow", "Action": ["s3:GetObject", "s3:PutObject"],
   "Resource": "arn:aws:s3:::autocare-code-$ACCOUNT-$REGION/*"},
  {"Effect": "Allow",
   "Action": ["lambda:Get*", "lambda:List*", "lambda:UpdateFunctionCode", "lambda:UpdateFunctionConfiguration"],
   "Resource": "arn:aws:lambda:$REGION:$ACCOUNT:function:autocare-360-*"}]}
JSON
)
if aws iam get-role --role-name $ROLE >/dev/null 2>&1; then
  aws iam update-assume-role-policy --role-name $ROLE --policy-document "$TRUST"
else
  aws iam create-role --role-name $ROLE --assume-role-policy-document "$TRUST" >/dev/null
fi
aws iam put-role-policy --role-name $ROLE --policy-name deploy --policy-document "$POLICY"

echo "Trusts: $SUBJECT"
echo "Save this in GitHub as a repository variable called AWS_DEPLOY_ROLE:"
echo "arn:aws:iam::$ACCOUNT:role/$ROLE"
