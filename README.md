# AutoCare 360

A vehicle service tracker for car owners, garages and an admin, running on AWS.

- **Live app:** https://5lyt5fcrm4.execute-api.eu-west-1.amazonaws.com
- **Python library:** see [autocare-utils](autocare-utils/README.md)

## Folders

| Folder | Contents |
| --- | --- |
| `autocare-utils` | Python library (VIN, service dates, costs, invoices, health score) |
| `backend` | FastAPI API, using boto3 for AWS |
| `frontend` | Next.js website; `frontend/out` is the built copy |
| `deploy` | files that put the app on AWS |

## Run it on your computer

Needs Python 3.11 or later and an internet connection the first time.
No AWS account is needed: AWS is simulated, and data resets on every restart.

1. Windows: double-click `start.bat`. Mac or Linux: run `./start.sh`
2. Open http://localhost:8000 (API documentation: http://localhost:8000/docs)

### Demo logins (simulated mode only)

Password: `autocare-demo`

- `owner@example.com`
- `garage@example.com`
- `admin@example.com`

## Change the website

Needs Node.js 20.9 or later.

```bash
cd frontend
npm install
npm run dev
```

Then open http://localhost:3000

Keep the backend running as above. `npm run build` updates `frontend/out`.

## Run the tests (after starting the app once)

Windows:

```bat
cd backend
.venv\Scripts\python -m pytest tests ../autocare-utils/tests
```

Mac or Linux:

```bash
cd backend
.venv/bin/python -m pytest tests ../autocare-utils/tests
```

## Cloud services called from code

| Service | Used for | File |
| --- | --- | --- |
| DynamoDB | all data | `backend/app/repository.py` |
| S3 | documents, receipts, invoices | `backend/app/files.py` |
| SQS | queue for outgoing emails | `backend/app/mail.py` |
| SES | reminder and booking emails | `backend/app/mail.py` |
| SNS | alerts admins to new garages | `backend/app/mail.py` |

Lambda handlers: `mail.py` sends queued emails (SQS); `jobs.py` sends daily reminders (EventBridge).

## Simulated mode limits

Emails and admin alerts are not really sent.

## Deployment (AWS)

- `deploy/template.yaml`: CloudFormation file that creates every AWS resource
- `deploy/app.zip`: the packed app that Lambda runs (made by `deploy/build.sh`)

1. In the AWS console choose a region, such as Europe (Ireland).
2. Open CloudShell, choose Actions, Upload file, and upload `autocare-360.zip`.
3. Unzip it:

   ```bash
   unzip -q -o autocare-360.zip
   ```

4. Deploy (prints the live address):

   ```bash
   bash autocare-360/deploy/deploy.sh YOUR-EMAIL
   ```

5. Click both confirmation links that AWS emails you: one for sending email (SES) and one for receiving admin alerts (SNS).
6. Create an account on the live site, then make it the admin:

   ```bash
   bash autocare-360/deploy/make-admin.sh THAT-EMAIL
   ```

To update: rebuild with `deploy/build.sh`, upload again, run `deploy.sh` with no email.

## Automatic deployment (GitHub Actions)

Every push to `main` runs the tests, then deploys the new code: `.github/workflows/python-app.yml`

Set it up once: run `bash setup-github.sh OWNER/REPO` in CloudShell (the file is in `deploy`), then save the role it prints as a GitHub Actions variable called `AWS_DEPLOY_ROLE`.

## How it works

- Request path: browser, API Gateway (HTTPS), Lambda (FastAPI and website), DynamoDB and S3.
- Background: SQS starts the email Lambda; EventBridge starts the reminders Lambda daily.
- New SES accounts can only send to confirmed addresses.