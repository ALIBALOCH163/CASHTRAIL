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
GEMINI_MODELS = [m.strip() for m in os.environ.get(
    "GEMINI_MODEL", "gemini-3.5-flash-lite,gemini-3.5-flash,gemini-3.6-flash").split(",")]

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
    payload = json.dumps({
        "contents": [{"parts": [
            {"inline_data": {"mime_type": media_type, "data": image_b64}},
            {"text": PROMPT},
        ]}],
        "generationConfig": {"temperature": 0},
    }).encode("utf-8")
    data, last_err = None, ""
    for model in GEMINI_MODELS:
        url = ("https://generativelanguage.googleapis.com/v1beta/models/"
               + model + ":generateContent")
        req = urllib.request.Request(
            url, data=payload, method="POST",
            headers={"Content-Type": "application/json", "x-goog-api-key": GEMINI_KEY})
        try:
            with urllib.request.urlopen(req, timeout=26) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            break
        except urllib.error.HTTPError as e:
            last_err = "Gemini error %s (%s): %s" % (e.code, model, e.read().decode("utf-8")[:300])
            if e.code == 404:  # model retired for this key, try the next one
                continue
            raise RuntimeError(last_err)
    if data is None:
        raise RuntimeError(last_err or "No Gemini model worked")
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
