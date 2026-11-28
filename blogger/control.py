"""Authenticated Blogger control client. Never logs credentials."""
import hashlib
import hmac
import json
import os
import re
import secrets
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ALLOWED = {"status", "ensure_today"}
PERMANENT = {"UNAUTHORIZED", "INVALID_REQUEST", "BLOGGER_CONFIG_MISMATCH",
             "DAILY_GUARD_MISMATCH", "BLOGGER_READ_401", "BLOGGER_READ_403"}

def command():
    event = os.getenv("GITHUB_EVENT_NAME", "")
    if event == "push":
        return json.loads(Path("blogger/request.json").read_text(encoding="utf-8"))["action"]
    return os.getenv("REQUESTED_ACTION") or "ensure_today"

def call(url, secret, action):
    ts = int(time.time())
    nonce = secrets.token_hex(16)
    message = "\n".join(("v1", str(ts), nonce, action))
    sig = hmac.new(secret.encode(), message.encode(), hashlib.sha256).hexdigest()
    data = json.dumps({"action": action, "ts": ts, "nonce": nonce, "sig": sig}).encode()
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=420) as res:
            final = urllib.parse.urlparse(res.geturl())
            if final.scheme != "https" or final.hostname not in {"script.google.com", "script.googleusercontent.com"}:
                return {"ok": False, "code": "UNEXPECTED_REDIRECT"}
            result = json.loads(res.read(65536))
            if not isinstance(result, dict) or not isinstance(result.get("ok"), bool):
                return {"ok": False, "code": "INVALID_RESPONSE"}
            return result
    except urllib.error.HTTPError as exc:
        return {"ok": False, "code": f"HTTP_{exc.code}"}
    except (OSError, ValueError):
        return {"ok": False, "code": "NETWORK_OR_RESPONSE_ERROR"}

def safe_code(value):
    value = str(value or "UNKNOWN")
    return value if re.fullmatch(r"[A-Z0-9_]{1,80}", value) else "UNKNOWN"

def report(result, action):
    ok = result.get("ok") is True
    published = result.get("state") == "published" and isinstance(result.get("post"), dict) and bool(result["post"].get("id"))
    success = ok and (action == "status" or published)
    code = safe_code(result.get("code") or ("VERIFIED" if published else "MISSING"))
    day = str(result.get("day", ""))
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", day):
        day = ""
    desc = f"Blogger {day}: " + ("yayinda" if success and published else "yayin yok" if success else code)
    print(desc)
    server = os.getenv("GITHUB_SERVER_URL", "https://github.com")
    repo = os.getenv("GITHUB_REPOSITORY", "")
    run = os.getenv("GITHUB_RUN_ID", "")
    target = f"{server}/{repo}/actions/runs/{run}"
    post_url = result.get("post", {}).get("url", "") if published else ""
    parsed = urllib.parse.urlparse(post_url)
    if parsed.scheme in {"https", "http"} and parsed.hostname == "kartvizittasarimrehberi.blogspot.com":
        target = urllib.parse.urlunparse(parsed._replace(scheme="https"))
        print("Verified post:", target)
    summary = os.getenv("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as f:
            f.write(f"## Blogger kontrolü\n\n- Komut: {action}\n- Sonuç: {desc}\n- Bağlantı: {target}\n")
    token = os.getenv("GITHUB_TOKEN")
    sha = os.getenv("GITHUB_SHA")
    if token and repo and sha:
        api = os.getenv("GITHUB_API_URL", "https://api.github.com")
        body = json.dumps({"state": "success" if success else "failure",
                           "context": "blogger/remote-control",
                           "description": desc[:140], "target_url": target}).encode()
        req = urllib.request.Request(f"{api}/repos/{repo}/statuses/{sha}", data=body,
              headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json",
                       "Content-Type": "application/json", "X-GitHub-Api-Version": "2022-11-28"}, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=30):
                pass
        except (OSError, ValueError):
            print("GitHub durum kaydi yazilamadi.", file=sys.stderr)
            return 1
    return 0 if success else 1

def main():
    try:
        action = command()
    except (OSError, ValueError, KeyError):
        return report({"ok": False, "code": "INVALID_REQUEST"}, "status")
    if action not in ALLOWED:
        return report({"ok": False, "code": "INVALID_REQUEST"}, "status")
    url = os.getenv("BLOGGER_WEBAPP_URL", "").strip()
    secret = os.getenv("BLOGGER_CONTROL_SECRET", "")
    if not re.fullmatch(r"https://script\.google\.com/macros/s/[A-Za-z0-9_-]+/exec", url) or len(secret) < 32:
        return report({"ok": False, "code": "NOT_CONFIGURED"}, action)
    result = {}
    for attempt in range(3):
        result = call(url, secret, action)
        if result.get("ok") is True or result.get("code") in PERMANENT:
            break
        if attempt < 2:
            time.sleep(60 * (attempt + 1))
    return report(result, action)

if __name__ == "__main__":
    sys.exit(main())
