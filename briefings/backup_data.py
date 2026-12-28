"""Gets fresh backup data for a stock briefing when moomoo can't be used (sign-in expired).

    python3 briefings/backup_data.py /tmp/data.json

Asks GitHub Actions for it by pushing ops/briefing-data, waits for the briefing-data branch to
carry this request's answer (usually 1-2 minutes, at most 8) and saves it. See agent/briefing_data.py.
"""
import json
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REQUEST = "ops/briefing-data"


def git(*args, check=True):
    r = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True)
    if check and r.returncode:
        sys.exit(f"git {args[0]} failed: {r.stderr.strip()[-300:]}")
    return r


def main():
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    git("fetch", "-q", "origin", "main")
    git("checkout", "-q", "--detach", "origin/main")
    (ROOT / REQUEST).write_text(stamp + "\n")
    git("add", REQUEST)
    git("commit", "-qm", "Briefing: ask for backup data")
    for _ in range(3):  # another job may push at the same moment
        if git("push", "-q", "origin", "HEAD:main", check=False).returncode == 0:
            break
        git("pull", "-q", "--rebase", "origin", "main")
    else:
        sys.exit("could not push the request")
    end = time.time() + 480
    while time.time() < end:
        time.sleep(10)
        if git("fetch", "-q", "origin", "+briefing-data:refs/remotes/origin/briefing-data", check=False).returncode:
            continue
        text = git("show", "origin/briefing-data:data.json").stdout
        if json.loads(text)["request"] == stamp:
            Path(sys.argv[1]).write_text(text)
            print(f"saved {sys.argv[1]}")
            return
    sys.exit("no backup data after 8 minutes")


if __name__ == "__main__":
    main()
