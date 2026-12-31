AUTOCARE 360
Vehicle service tracker for car owners, garages and an admin.

FOLDERS
  autocare-utils   Python library (VIN, service dates, costs, invoices, health score)
  backend          FastAPI API, using boto3 for AWS
  frontend         Next.js website; frontend/out is the built copy
  deploy           files that put the app on AWS

RUN IT ON YOUR COMPUTER
  Needs Python 3.11 or later and an internet connection the first time.
  No AWS account is needed: AWS is simulated, and data resets on every restart.
  1. Windows: double-click start.bat.  Mac or Linux: run ./start.sh
  2. Open http://localhost:8000    (API documentation: http://localhost:8000/docs)

DEMO LOGINS (simulated mode only), password: autocare-demo
  owner@example.com    garage@example.com    admin@example.com

CHANGE THE WEBSITE
  Needs Node.js 20.9 or later.
  cd frontend, npm install, npm run dev     then open http://localhost:3000
  Keep the backend running as above. "npm run build" updates frontend/out.

RUN THE TESTS (after starting the app once)
  cd backend
  Windows:       .venv\Scripts\python -m pytest tests ../autocare-utils/tests
  Mac or Linux:  .venv/bin/python -m pytest tests ../autocare-utils/tests

CLOUD SERVICES CALLED FROM CODE
  DynamoDB   all data                       backend/app/repository.py
  S3         documents, receipts, invoices  backend/app/files.py
  SQS        queue for outgoing emails      backend/app/mail.py
  SES        reminder and booking emails    backend/app/mail.py
  SNS        alerts admins to new garages   backend/app/mail.py
  Lambda handlers: mail.py sends queued emails (SQS); jobs.py sends daily reminders (EventBridge).

SIMULATED MODE LIMITS
  Emails and admin alerts are not really sent.

DEPLOYMENT (AWS)
  deploy/template.yaml   CloudFormation file that creates every AWS resource
  deploy/app.zip         the packed app that Lambda runs (made by deploy/build.sh)
  1. In the AWS console choose a region, such as Europe (Ireland).
  2. Open CloudShell, choose Actions, Upload file, and upload autocare-360.zip.
  3. unzip -q -o autocare-360.zip
  4. bash autocare-360/deploy/deploy.sh YOUR-EMAIL     (prints the live address)
  5. Click both confirmation links that AWS emails you: one for sending email (SES)
     and one for receiving admin alerts (SNS).
  6. Create an account on the live site, then make it the admin:
     bash autocare-360/deploy/make-admin.sh THAT-EMAIL
  To update: rebuild with deploy/build.sh, upload again, run deploy.sh with no email.

AUTOMATIC DEPLOYMENT (GitHub Actions)
  Every push to main runs the tests, then deploys the new code: .github/workflows/python-app.yml
  Set it up once: run  bash setup-github.sh OWNER/REPO  in CloudShell (the file is in deploy),
  then save the role it prints as a GitHub Actions variable called AWS_DEPLOY_ROLE.

  Request path: browser, API Gateway (HTTPS), Lambda (FastAPI and website), DynamoDB and S3.
  Background: SQS starts the email Lambda; EventBridge starts the reminders Lambda daily.
  New SES accounts can only send to confirmed addresses.

AI USE
  Built with help from Claude (Anthropic): planning, code, tests and this readme.
  Keep this accurate and declare it in the report as the brief requires.
