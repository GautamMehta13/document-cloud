# Document Cloud

A serverless document-processing platform built on AWS. Upload text documents or images, extract content, and inspect word counts, frequent keywords and text previews from a responsive dashboard.

## Public demonstration

[Open the dashboard](https://gautammehta13.github.io/document-cloud/web/). The browser demo processes text locally; connect a deployed AWS endpoint to exercise the cloud workflow.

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

The API creates job records and time-limited upload URLs. S3 events enqueue processing jobs. A separate Lambda extracts UTF-8 text or uses Textract for image OCR, calculates document statistics, and updates DynamoDB. The dashboard polls the job endpoint and exports JSON results.

- Local preview: TXT, Markdown, CSV, LOG
- AWS deployment: the same formats plus PNG and JPEG OCR
- File limit: 5 MB
- Private encrypted storage, scoped IAM roles, authentication token, API throttling, seven-day data expiry, SQS retries and dead-letter monitoring

## Run the local preview

Requires Python 3.9+ with no additional dependencies.

```sh
python3 backend/local.py
```

Open http://127.0.0.1:8765 and upload a UTF-8 text file.

## Deploy to AWS

Requires Terraform 1.5+, configured AWS credentials, and a region supporting Textract. The default region is eu-central-1; override it if needed. AWS charges may apply. This repository provides infrastructure configuration; actual AWS deployment requires an AWS account and has not been verified by the local test.

```sh
export TF_VAR_access_token="$(openssl rand -hex 32)"
terraform -chdir=infra init
terraform -chdir=infra plan
terraform -chdir=infra apply
terraform -chdir=infra output -raw api_url
```

Run the local dashboard, open **Cloud connection**, enter the API URL and the access token from your shell, and connect. Keep the token and Terraform state private. The demo uses a single shared access token and is intended for a private portfolio demonstration.

If hosting the dashboard separately, set the Terraform variable web_origin to the exact dashboard origin and redeploy. CloudWatch logs expose job status, and a CloudWatch alarm monitors the dead-letter queue. Configure an alarm action if notification delivery is required.

To clean up, empty the project's S3 bucket and run terraform destroy in infra.

## Validation

```sh
python3 -m unittest discover -s tests
python3 -m compileall -q backend
terraform -chdir=infra init -backend=false
terraform -chdir=infra validate
```

GitHub Actions runs the processing tests and Terraform validation on pushes and pull requests.

## Portfolio description

Developed a serverless document-processing platform with a responsive dashboard, event-driven AWS architecture, asynchronous job processing, private S3 storage, DynamoDB, Lambda and Terraform infrastructure. Added automated validation, retry handling, and monitoring configuration.

## Limitations

The local preview stores jobs in memory and processes text synchronously. The AWS workflow uses SQS and durable storage. PDF and multi-page OCR, multi-tenant identity, automated AWS deployment and production-grade job recovery are future extensions. Jobs exhausting SQS retries are available in the dead-letter queue for investigation.
