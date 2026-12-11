import base64
import json
import os
import time
import urllib.error
import urllib.request

import boto3
from boto3.dynamodb.conditions import Key

table = boto3.resource("dynamodb").Table(os.environ.get("TABLE", "CashTrail"))
GEMINI_KEY = os.environ.get("GEMINI_API_KEY", "")
GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")

PROMPT = """This is a photo of a courier company's payment statement from Pakistan.
It may be handwritten or printed, in English, Urdu or Roman Urdu.
List every row as a JSON array. Each item must have:
  "ref":  the order number or reference (string, "" if none),
  "name": the customer name (string, "" if none),
  "paid": the amount the courier paid, as a number in rupees.
Return ONLY the JSON array. No other text. If you cannot read a row, skip it."""


def reply(code, body):
    return {
        "statusCode": code,
        "headers": {"Content-Type": "application/json"},
        "body": json.dumps(body),
    }


def read_statement(image_b64, media_type):
    if not GEMINI_KEY:
        raise RuntimeError("GEMINI_API_KEY is not set in Lambda environment variables")
    url = ("https://generativelanguage.googleapis.com/v1beta/models/"
           + GEMINI_MODEL + ":generateContent")
    payload = {
        "contents": [{"parts": [
            {"inline_data": {"mime_type": media_type, "data": image_b64}},
            {"text": PROMPT},
        ]}],
        "generationConfig": {"temperature": 0},
    }
    req = urllib.request.Request(
        url, data=json.dumps(payload).encode("utf-8"), method="POST",
        headers={"Content-Type": "application/json", "x-goog-api-key": GEMINI_KEY})
    try:
        with urllib.request.urlopen(req, timeout=25) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        raise RuntimeError("Gemini error %s: %s" % (e.code, e.read().decode("utf-8")[:150]))
    parts = data["candidates"][0]["content"]["parts"]
    text = "".join(p.get("text", "") for p in parts)
    rows = json.loads(text[text.index("["): text.rindex("]") + 1])
    return [
        {"ref": str(r.get("ref", "")), "name": str(r.get("name", "")),
         "paid": float(r.get("paid") or 0)}
        for r in rows if isinstance(r, dict)
    ]


def lambda_handler(event, context):
    http = event.get("requestContext", {}).get("http", {})
    method, path = http.get("method"), http.get("path", "")

    if method == "GET" and path.endswith("/history"):
        try:
            res = table.query(KeyConditionExpression=Key("pk").eq("STATEMENT"),
                              ScanIndexForward=False, Limit=5)
            return reply(200, {"items": [
                {"time": i["sk"], "rows": json.loads(i["rows"])} for i in res["Items"]]})
        except Exception as e:
            return reply(500, {"error": "History error: " + str(e)[:150]})

    if method == "POST" and path.endswith("/statement"):
        try:
            body = json.loads(event.get("body") or "{}")
            base64.b64decode(body["image_base64"])  # quick check that it is valid base64
            rows = read_statement(body["image_base64"], body.get("media_type", "image/jpeg"))
        except Exception as e:  # unreadable photo, bad JSON from model, etc.
            return reply(400, {"error": "Could not read the photo: " + str(e)[:150]})
        saved = True
        try:
            table.put_item(Item={"pk": "STATEMENT", "sk": str(int(time.time())),
                                 "rows": json.dumps(rows)})
        except Exception as e:  # the demo still works if saving fails
            print("DynamoDB save failed:", e)
            saved = False
        return reply(200, {"rows": rows, "saved": saved})

    return reply(404, {"error": "not found"})