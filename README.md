# Document Cloud

A serverless document-processing platform built on AWS. Upload PDFs, text documents or images, extract content, and inspect word counts, frequent keywords and text previews from a responsive dashboard.

## Public demonstration

[Open the dashboard](https://gautammehta13.github.io/document-cloud/web/). The public browser demo processes PDF text and text documents locally. The deployed AWS backend runs in eu-north-1 and is available through the dashboard Cloud connection panel with individual Cognito sign-in. The live text-processing pipeline has passed an end-to-end smoke test.

## Architecture

```mermaid
flowchart TD
    UI[Dashboard] --> API[HTTP API Gateway]
    API --> L[API Lambda]
    L --> DB[DynamoDB jobs]
    L --> UI
    UI -->|Presigned upload| S3[Private S3 bucket]
    S3 --> Q[SQS queue]
    Q --> W[Worker Lambda]
    W --> TEX[Textract OCR]
    W --> DB
    Q --> DLQ[Dead-letter queue]
    W --> CW[CloudWatch]
```

The API creates job records and time-limited upload URLs. S3 events enqueue processing jobs. A separate Lambda extracts UTF-8 or PDF text using pypdf, or uses Textract for image OCR, calculates document statistics, and updates DynamoDB. The dashboard polls the job endpoint and exports JSON results.

- Local preview: PDF, TXT, Markdown, CSV, LOG
- AWS deployment: PDF, TXT, Markdown, CSV, LOG. PNG and JPEG OCR is optional in regions supporting Textract.
- File limit: 5 MB. PDFs may contain up to 50 pages. Scanned and password-protected PDFs require additional processing.
- Private encrypted storage, scoped IAM roles, Cognito JWT authentication, API throttling, seven-day data expiry, SQS retries and dead-letter monitoring

## Run the local preview

Requires Python 3.9+ and pypdf.

```sh
python3 -m pip install -r requirements.txt
python3 backend/local.py
```

Open http://127.0.0.1:8765 and upload a text-based PDF or UTF-8 text file.

## Deploy to AWS

Requires Terraform 1.5+ and configured AWS credentials. The default region is eu-central-1; the verified deployment is in eu-north-1. Set TF_VAR_enable_ocr=true only when Textract is available in your chosen region. AWS charges may apply.

```sh
export TF_VAR_web_callback=https://gautammehta13.github.io/document-cloud/web/
export TF_VAR_region=eu-north-1
export TF_VAR_web_origin=https://gautammehta13.github.io
python3 -m pip install --no-compile --target backend -r requirements.txt
terraform -chdir=infra init
terraform -chdir=infra plan
terraform -chdir=infra apply
terraform -chdir=infra output -raw api_url
```

Set public endpoint, Cognito domain, client ID and callback URL in web/cloud-config.js from Terraform outputs. Login uses OAuth authorization code with PKCE and a short-lived access token. Invite-only registration protects the AWS account. Each job is associated with its verified Cognito subject; previous ownerless jobs expire automatically. Keep Terraform state private. The public browser demo remains available without sign-in.

If hosting the dashboard separately, set the Terraform variable web_origin to the exact dashboard origin and redeploy. CloudWatch logs expose job status, and a CloudWatch alarm monitors the dead-letter queue. CloudWatch alarms for rejected uploads, client errors and dead-letter messages publish to an SNS topic. Subscribe a confirmed destination to receive notifications.

To clean up, empty the project's S3 bucket and run terraform destroy in infra.

## Validation

```sh
python3 -m unittest discover -s tests
python3 -m compileall -q backend
terraform -chdir=infra init -backend=false
terraform -chdir=infra validate
```

GitHub Actions runs the processing tests and Terraform validation on pushes and pull requests. The deployed AWS text processing smoke test passed on 26 December 2026. Run it against your deployment with DOCUMENT_CLOUD_API and DOCUMENT_CLOUD_ACCESS_TOKEN set: python3 tests/smoke_cloud.py.

## Portfolio description

Developed a serverless document-processing platform with a responsive dashboard, event-driven AWS architecture, asynchronous job processing, private S3 storage, DynamoDB, Lambda and Terraform infrastructure. Added automated validation, retry handling, and monitoring configuration.

## Limitations

The local preview stores jobs in memory and processes text synchronously. The AWS workflow uses SQS and durable storage. The Stockholm deployment has OCR disabled because its Textract endpoint is unavailable. Scanned PDF and multi-page OCR, automated AWS deployment and production-grade job recovery are future extensions. Jobs exhausting SQS retries are available in the dead-letter queue for investigation.


## Security

- Every cloud route uses API Gateway JWT authorization. The worker stores jobs under the verified user subject, denies access by other users, and rejects expired job reads.
- Signed uploads require an exact length and a create-only condition. The bucket requires TLS and blocks public access.
- The worker screens document signatures, text encoding, an antivirus test signature and active PDF content before extraction. It fails closed for unreadable PDFs. These checks are a limited screening layer, not a complete malware scanner. GuardDuty Malware Protection is restricted in the current AWS account.
- GitHub Actions audits the Python and JavaScript dependency versions and runs Bandit static analysis on push, pull requests and weekly.
- Security alarms publish to SNS. A confirmed subscriber is required for delivery.
