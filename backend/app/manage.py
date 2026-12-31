"""One-off commands for real AWS.

python -m app.manage setup    create the tables, bucket, queue and topic
python -m app.manage admin    create an admin account
"""

import getpass
import sys

from . import auth, aws, schemas

if __name__ == "__main__":
    command = sys.argv[1] if len(sys.argv) == 2 else ""
    if command == "setup":
        aws.create_resources()
        print("AWS resources are ready")
    elif command == "admin":
        # The signup rules check the input; only the role differs.
        details = schemas.Signup(
            name=input("Name: "), email=input("Email: "),
            password=getpass.getpass("Password: "), role="owner",
        )
        auth.create_user(details.name, details.email, details.password, "admin")
        print("Admin created")
    else:
        sys.exit(__doc__)
