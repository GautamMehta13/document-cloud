"""Run an authenticated end-to-end smoke test against a deployed AWS stack."""
import json
import os
import time
from pdf_fixture import sample_pdf
from urllib.request import Request, urlopen

API = os.environ["DOCUMENT_CLOUD_API"].rstrip("/")
TOKEN = os.environ["TF_VAR_access_token"]
DATA = b"Cloud cloud AWS\nServerless processing"

def api(path, method="GET", body=None):
    headers = {"Authorization": f"Bearer {TOKEN}"}
    if body is not None:
        headers["Content-Type"] = "application/json"
    request = Request(API + path, data=body, headers=headers, method=method)
    with urlopen(request, timeout=30) as response:
        return json.load(response)

def test_document(name, data, expected_words):
    job = api("/documents", "POST", json.dumps({"name": name, "size": len(data)}).encode())
    with urlopen(Request(job["uploadUrl"], data=data, method="PUT"), timeout=30) as response:
        assert response.status == 200
    print("S3 upload successful")
    for _ in range(60):
        result = api("/documents/" + job["id"])
        if result["status"] == "completed":
            assert result["result"]["words"] == expected_words
            print(f"AWS end-to-end test passed for {name}: API Gateway, S3, SQS, Lambda, DynamoDB")
            print(json.dumps(result["result"], indent=2))
            return
        if result["status"] == "failed":
            raise RuntimeError(result["result"]["error"])
        time.sleep(2)
    raise RuntimeError("Processing timed out")

if __name__ == "__main__":
    test_document("smoke-test.txt", DATA, 5)
    test_document("smoke-test.pdf", sample_pdf(), 3)
