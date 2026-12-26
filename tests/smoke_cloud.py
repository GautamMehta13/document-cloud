"""Run an authenticated end-to-end smoke test against a deployed AWS stack."""
import json
import os
import time
from pdf_fixture import sample_pdf
from urllib.request import Request, urlopen

API = os.environ["DOCUMENT_CLOUD_API"].rstrip("/")
TOKEN = os.environ["DOCUMENT_CLOUD_ACCESS_TOKEN"]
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
    with urlopen(Request(job["uploadUrl"], data=data, headers=job.get("uploadHeaders", {}), method="PUT"), timeout=30) as response:
        assert response.status == 200
    print("S3 upload successful")
    for _ in range(60):
        result = api("/documents/" + job["id"])
        if result["status"] == "completed":
            assert result["result"]["words"] == expected_words
            print(f"AWS end-to-end test passed for {name}: API Gateway, S3, SQS, Lambda, DynamoDB")
            print(json.dumps(result["result"], indent=2))
            return job["id"]
        if result["status"] == "failed":
            raise RuntimeError(result["result"]["error"])
        time.sleep(2)
    raise RuntimeError("Processing timed out")

def test_rejected_upload():
    from urllib.error import HTTPError
    data = b"Invalid PDF fixture"
    job = api("/documents", "POST", json.dumps({"name": "screening-test.pdf", "size": len(data)}).encode())
    request = Request(job["uploadUrl"], data=data, headers=job.get("uploadHeaders", {}), method="PUT")
    with urlopen(request, timeout=30) as response:
        assert response.status == 200
    try:
        urlopen(request, timeout=30)
    except HTTPError as error:
        assert error.code in {409, 412}
        print("Duplicate upload denied")
    else:
        raise AssertionError("Upload overwrote an existing document")
    for _ in range(60):
        result = api("/documents/" + job["id"])
        if result["status"] == "failed":
            assert "PDF signature" in result["result"]["error"]
            print("Invalid PDF rejected by deployed screening")
            return
        assert result["status"] != "completed"
        time.sleep(2)
    raise RuntimeError("Screening timed out")

if __name__ == "__main__":
    job_id = test_document("smoke-test.txt", DATA, 5)
    test_document("smoke-test.pdf", sample_pdf(), 3)
    test_rejected_upload()
    if os.environ.get("DOCUMENT_CLOUD_SECOND_TOKEN"):
        from urllib.error import HTTPError
        request = Request(API + "/documents/" + job_id, headers={"Authorization": "Bearer " + os.environ["DOCUMENT_CLOUD_SECOND_TOKEN"]})
        try:
            urlopen(request, timeout=30)
        except HTTPError as error:
            assert error.code == 404, error.code
            print("Cross-user document access denied")
        else:
            raise AssertionError("Cross-user access was allowed")

