#!/usr/bin/env python3
"""Send an isolated Night 0 smoke scenario to the deployed Night Watch API."""
import copy
import json
import sys
import urllib.error
import urllib.request
import uuid
from pathlib import Path

BASE_URL = sys.argv[1].rstrip("/") if len(sys.argv) > 1 else "https://ruet-nightwatch-2k27.onrender.com"
SAMPLE = Path(__file__).with_name("Night_Watch_Night_0.json")


def post(event):
    body = json.dumps(event, separators=(",", ":")).encode()
    request = urllib.request.Request(
        BASE_URL + "/decide",
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=150) as response:
            return response.status, json.loads(response.read())
    except urllib.error.HTTPError as error:
        detail = error.read().decode(errors="replace")
        raise RuntimeError(f"HTTP {error.code}: {detail}") from error


def show(label, result):
    status, body = result
    print(f"{label}: HTTP {status}")
    print(json.dumps(body, indent=2, ensure_ascii=False))


def main():
    deliveries = json.loads(SAMPLE.read_text())["deliveries"]
    session_id = "video-demo-" + uuid.uuid4().hex[:10]

    start = copy.deepcopy(deliveries[0]["event"])
    start["session_id"] = session_id
    show("SESSION_START", post(start))

    for item in deliveries[1:5]:
        event = copy.deepcopy(item["event"])
        event["session_id"] = session_id
        show(f"EVENT seq={event['seq']}", post(event))

    transfer = copy.deepcopy(deliveries[5]["event"])
    transfer["session_id"] = session_id
    transfer["amount"] = 50000
    result = post(transfer)
    show("HIGH-AMOUNT TRANSFER", result)

    replay = post(transfer)
    print("DUPLICATE REPLAY IDENTICAL:", replay == result)
    if result[0] != 200 or result[1].get("decision") != "DECLINE":
        raise SystemExit("Demo check failed: expected HTTP 200 and DECLINE.")
    if "R-ATO-02" not in result[1].get("matched_rules", []):
        raise SystemExit("Demo check failed: expected rule R-ATO-02.")
    if replay != result:
        raise SystemExit("Demo check failed: duplicate replay differed.")
    print("DEMO CHECK PASSED")


if __name__ == "__main__":
    main()
