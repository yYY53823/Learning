from __future__ import annotations

import json
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path


BASE_URL = "http://8.148.244.73:5000"
INPUT = Path(__file__).resolve().parent / "import_vocab" / "prepared_words.json"
REPORT = Path(__file__).resolve().parent / "import_vocab" / "import_report.json"


def request_json(url: str, method: str = "GET", data: dict | None = None):
    body = None if data is None else json.dumps(data, ensure_ascii=False).encode("utf-8")
    request = urllib.request.Request(
        url,
        data=body,
        method=method,
        headers={"Content-Type": "application/json; charset=utf-8"},
    )
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            return response.status, json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        payload = error.read().decode("utf-8", errors="replace")
        try:
            data = json.loads(payload)
        except json.JSONDecodeError:
            data = {"error": payload}
        return error.code, data


def add_word(word: dict) -> dict:
    for attempt in range(3):
        try:
            status, payload = request_json(f"{BASE_URL}/api/words", "POST", word)
            if status == 201:
                return {"english": word["english"], "status": "created"}
            if status == 409:
                return {"english": word["english"], "status": "exists"}
            return {
                "english": word["english"], "status": "failed",
                "http_status": status, "error": payload.get("error", str(payload)),
            }
        except Exception as error:
            if attempt == 2:
                return {"english": word["english"], "status": "failed", "error": str(error)}
            time.sleep(1.5 * (attempt + 1))
    raise AssertionError("unreachable")


def main() -> None:
    words = json.loads(INPUT.read_text(encoding="utf-8"))
    status, existing = request_json(f"{BASE_URL}/api/words")
    if status != 200:
        raise RuntimeError(f"Could not read current vocabulary: HTTP {status}")
    existing_words = {item["english"].casefold() for item in existing}
    pending = [word for word in words if word["english"].casefold() not in existing_words]
    skipped = len(words) - len(pending)
    print(json.dumps({
        "prepared": len(words), "existing_on_site": len(existing),
        "already_present": skipped, "pending": len(pending),
    }, ensure_ascii=False), flush=True)

    results = []
    with ThreadPoolExecutor(max_workers=6) as executor:
        futures = [executor.submit(add_word, word) for word in pending]
        for index, future in enumerate(as_completed(futures), start=1):
            results.append(future.result())
            if index % 100 == 0 or index == len(futures):
                created = sum(item["status"] == "created" for item in results)
                failed = sum(item["status"] == "failed" for item in results)
                print(json.dumps({
                    "processed": index, "total": len(futures),
                    "created": created, "failed": failed,
                }, ensure_ascii=False), flush=True)

    final_status, final_words = request_json(f"{BASE_URL}/api/words")
    final_stats_status, final_stats = request_json(f"{BASE_URL}/api/stats")
    report = {
        "prepared": len(words),
        "site_before": len(existing),
        "already_present": skipped,
        "created": sum(item["status"] == "created" for item in results),
        "conflicts": sum(item["status"] == "exists" for item in results),
        "failed": [item for item in results if item["status"] == "failed"],
        "site_after": len(final_words) if final_status == 200 else None,
        "stats": final_stats if final_stats_status == 200 else None,
    }
    REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False), flush=True)
    if report["failed"]:
        sys.exit(1)


if __name__ == "__main__":
    main()
