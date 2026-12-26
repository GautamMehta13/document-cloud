"""AWS Lambda API and SQS worker."""
import json
import logging
import os
import time
import uuid
from pathlib import PurePath
from urllib.parse import unquote_plus

import boto3
from botocore.exceptions import ClientError
from botocore.config import Config
from screening import screen_upload, UnsafeDocument
from processing import MAX_BYTES, SUPPORTED, DOCUMENT_TYPES, extract_document, summarize

log = logging.getLogger()
log.setLevel(logging.INFO)
s3 = boto3.client(
    "s3",
    endpoint_url=f"https://s3.{os.environ['AWS_REGION']}.amazonaws.com",
    config=Config(signature_version="s3v4", s3={"addressing_style": "virtual"}),
)
table = boto3.resource("dynamodb").Table(os.environ["TABLE"])
bucket = os.environ["BUCKET"]
ocr_enabled = os.environ.get("ENABLE_OCR", "false") == "true"

def response(status, data):
    return {"statusCode": status, "headers": {"content-type": "application/json"}, "body": json.dumps(data)}

def api(event, context):
    claims = event.get("requestContext", {}).get("authorizer", {}).get("jwt", {}).get("claims", {})
    owner = claims.get("sub")
    if not owner or claims.get("token_use") != "access":
        return response(401, {"error": "Sign in to access cloud processing."})
    method = event["requestContext"]["http"]["method"]
    path = event["rawPath"]
    if method == "POST" and path == "/documents":
        try:
            body = json.loads(event.get("body") or "{}")
            name = PurePath(body["name"]).name
            if any(ord(char) < 32 for char in name):
                raise ValueError()
            size = int(body["size"])
            allowed = SUPPORTED if ocr_enabled else DOCUMENT_TYPES
            if not name or len(name) > 180 or PurePath(name).suffix.lower() not in allowed or not 0 < size <= MAX_BYTES:
                raise ValueError()
        except (ValueError, KeyError, TypeError):
            return response(400, {"error": "Use a supported document up to 5 MB."})
        job_id = str(uuid.uuid4())
        key = f"uploads/{job_id}/{name}"
        table.put_item(Item={"id": job_id, "name": name, "key": key, "owner": owner, "size": size, "status": "awaiting_upload",
                             "created": int(time.time()), "expires": int(time.time()) + 604800})
        url = s3.generate_presigned_url("put_object", Params={"Bucket": bucket, "Key": key, "ContentLength": size, "IfNoneMatch": "*"}, ExpiresIn=300)
        return response(201, {"id": job_id, "uploadUrl": url, "uploadHeaders": {"If-None-Match": "*"}})
    if method == "GET" and path.startswith("/documents/"):
        job = table.get_item(Key={"id": path.rsplit("/", 1)[-1]}, ConsistentRead=True).get("Item")
        if not job or job.get("owner") != owner or int(job["expires"]) <= int(time.time()):
            return response(404, {"error": "Document not found"})
        return response(200, json.loads(json.dumps({key: value for key, value in job.items() if key not in {"owner", "key"}}, default=int)))
    return response(404, {"error": "Route not found"})

def process(record):
    key = unquote_plus(record["s3"]["object"]["key"])
    job_id = key.split("/")[1]
    job = table.get_item(Key={"id": job_id}, ConsistentRead=True).get("Item")
    if not job or job["key"] != key or job["status"] in {"completed", "failed"}:
        return
    table.update_item(Key={"id": job_id}, UpdateExpression="SET #s = :status",
                      ExpressionAttributeNames={"#s": "status"}, ExpressionAttributeValues={":status": "processing"})
    try:
        size = s3.head_object(Bucket=bucket, Key=key)["ContentLength"]
        if size > MAX_BYTES or size != job.get("size", size):
            raise UnsafeDocument("File length does not match the authorized upload.")
        data = s3.get_object(Bucket=bucket, Key=key)["Body"].read(MAX_BYTES + 1)
        suffix = PurePath(key).suffix.lower()
        screen_upload(data, suffix)
        if suffix in DOCUMENT_TYPES:
            content = extract_document(data, suffix)
        elif ocr_enabled:
            result = boto3.client("textract").detect_document_text(Document={"S3Object": {"Bucket": bucket, "Name": key}})
            content = "\n".join(b["Text"] for b in result["Blocks"] if b["BlockType"] == "LINE")
        else:
            raise ValueError("Image OCR is disabled in this deployment.")
        status, result = "completed", summarize(content)
    except UnsafeDocument as error:
        log.warning("SECURITY_REJECTED job=%s", job_id)
        status, result = "failed", {"error": str(error)}
    except ValueError as error:
        status, result = "failed", {"error": str(error)}
    except ClientError as error:
        if error.response["Error"]["Code"] not in {"InvalidParameterException", "UnsupportedDocumentException", "BadDocumentException", "DocumentTooLargeException"}:
            raise
        status, result = "failed", {"error": "Document could not be read."}
    table.update_item(Key={"id": job_id}, UpdateExpression="SET #s = :status, #r = :result",
                      ExpressionAttributeNames={"#s": "status", "#r": "result"},
                      ExpressionAttributeValues={":status": status, ":result": result})
    log.info("Document %s %s", job_id, status)

def worker(event, context):
    failures = []
    for message in event["Records"]:
        try:
            for record in json.loads(message["body"]).get("Records", []):
                process(record)
        except Exception:
            log.exception("Processing failed")
            failures.append({"itemIdentifier": message["messageId"]})
    return {"batchItemFailures": failures}
