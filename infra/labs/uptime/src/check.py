"""Decide whether one page is up. No Azure calls."""
import json
import socket
import urllib.error
import urllib.request


TIMEOUT_SECONDS = 10


def load_targets(raw):
    """Parse the UPTIME_TARGETS setting. Empty or broken input is an error."""
    if not raw or not str(raw).strip():
        raise ValueError("UPTIME_TARGETS is empty")
    targets = json.loads(raw)
    if not isinstance(targets, list) or not targets:
        raise ValueError("UPTIME_TARGETS must be a non-empty list")
    cleaned = []
    for item in targets:
        if not isinstance(item, dict):
            raise ValueError("each target must be an object")
        name = item.get("name")
        address = item.get("address")
        words = item.get("expected_words")
        if not name or not address or words is None:
            raise ValueError("each target needs name, address, and expected_words")
        cleaned.append({
            "name": str(name),
            "address": str(address),
            "expected_words": str(words),
        })
    return cleaned


def evaluate_response(status, body, expected_words):
    """Up only when the status is 200 and the expected words are present."""
    if status != 200:
        return False, "status"
    if expected_words not in (body or ""):
        return False, "content"
    return True, "ok"


def fetch(address, timeout=TIMEOUT_SECONDS):
    """GET one address. Returns status and body, or raises TimeoutError."""
    request = urllib.request.Request(address, method="GET")
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            body = response.read().decode("utf-8", errors="replace")
            return response.getcode(), body
    except urllib.error.HTTPError as error:
        body = error.read().decode("utf-8", errors="replace") if error.fp else ""
        return error.code, body
    except (TimeoutError, socket.timeout) as error:
        raise TimeoutError("timeout") from error
    except urllib.error.URLError as error:
        if isinstance(error.reason, (TimeoutError, socket.timeout)):
            raise TimeoutError("timeout") from error
        raise


def check_target(target, fetcher=fetch):
    """Check one target. Timeout and fetch errors count as down."""
    try:
        status, body = fetcher(target["address"])
    except TimeoutError:
        return {
            "target": target["name"],
            "ok": False,
            "status": 0,
            "reason": "timeout",
        }
    except Exception:
        return {
            "target": target["name"],
            "ok": False,
            "status": 0,
            "reason": "error",
        }
    ok, reason = evaluate_response(status, body, target["expected_words"])
    return {
        "target": target["name"],
        "ok": ok,
        "status": status,
        "reason": reason,
    }


def check_targets(targets, fetcher=fetch):
    return [check_target(target, fetcher=fetcher) for target in targets]
