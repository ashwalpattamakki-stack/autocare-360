#!/bin/bash
# Makes an existing account an admin: bash make-admin.sh you@example.com
# Create the account on the website first, as a car owner.
set -euo pipefail
[ $# -eq 1 ] || { echo "Add the account's email address"; exit 1; }
ID=$(python3 -c 'import sys, uuid; print(uuid.uuid5(uuid.NAMESPACE_URL, "mailto:" + sys.argv[1].lower()))' "$1")
aws dynamodb update-item --table-name autocare-users --key "{\"id\":{\"S\":\"$ID\"}}" \
  --update-expression "SET #r = :admin" --condition-expression "attribute_exists(id)" \
  --expression-attribute-names '{"#r":"role"}' --expression-attribute-values '{":admin":{"S":"admin"}}'
echo "$1 is now an admin. Log out and in again."
