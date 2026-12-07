"""Save the Facebook queue's new statuses to main without ever losing them (Dec. 7, 2026).

Why: the workflow used to commit content/social_queue.json and run `git pull --rebase`. When the daily run had
pushed its own change to the queue in the meantime, the rebase hit a conflict and the step failed, so the
"published" statuses were never saved. The next run saw those Stories as still "queued" and posted them again
(Dec. 4 and Dec. 5 Stories went out twice).

What this does instead, up to 5 tries:
  1. Find the entries this run changed: compare the working file with the committed version (git HEAD).
  2. Fetch the newest main and take ITS queue as the base (so anything the daily run added is kept).
  3. Copy this run's status fields onto the matching entries by id. An entry this run handled wins over the
     same entry still "queued" on main; an entry main already marked done is left alone.
  4. Commit and push. If the push is rejected because main moved again, start over from step 2.
Exits 1 if it can't save after 5 tries, so the failure is loud (a GitHub email) rather than silent.

Usage (from the repo root, in GitHub Actions):  python3 scripts/fb_queue_save.py
"""
import json
import pathlib
import subprocess
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parent.parent
REL = "content/social_queue.json"
QUEUE = ROOT / REL
FIELDS = ("status", "post_id", "error", "done_at", "video_id")
MSG = "Facebook queue: update status [skip ci]"


def git(*args, check=True):
    return subprocess.run(["git", *args], cwd=ROOT, check=check, capture_output=True, text=True)


def load(text):
    return json.loads(text) if text and text.strip() else []


def changed_entries(before, after):
    """Entries in `after` whose status fields differ from `before` (matched by id)."""
    old = {x["id"]: x for x in before}
    out = {}
    for x in after:
        o = old.get(x["id"], {})
        if any(x.get(f) != o.get(f) for f in FIELDS):
            out[x["id"]] = {f: x[f] for f in FIELDS if f in x}
    return out


def merge(base, updates):
    """Apply this run's status fields onto main's queue. Never downgrade an entry main already finished."""
    for x in base:
        u = updates.get(x["id"])
        if not u:
            continue
        if x.get("status") not in (None, "queued") and x.get("status") != u.get("status"):
            print(f'{x["id"]}: main already says {x["status"]}; keeping it (this run had {u.get("status")})')
            continue
        for f in FIELDS:
            x.pop(f, None)
        x.update(u)
    return base


def main():
    head = git("show", f"HEAD:{REL}", check=False).stdout
    updates = changed_entries(load(head), load(QUEUE.read_text()) if QUEUE.exists() else [])
    if not updates:
        print("queue: nothing to save")
        return 0
    print(f"queue: saving {len(updates)} status change(s): {', '.join(sorted(updates))}")
    git("config", "user.name", "Bay View Bulletin")
    git("config", "user.email", "bayviewbulletin@users.noreply.github.com")
    for attempt in range(1, 6):
        git("fetch", "-q", "--depth", "1", "origin", "main")
        git("reset", "-q", "--hard", "origin/main")
        q = merge(load(QUEUE.read_text()) if QUEUE.exists() else [], updates)
        QUEUE.write_text(json.dumps(q, indent=2, ensure_ascii=False) + "\n")
        git("add", REL)
        if git("diff", "--cached", "--quiet", check=False).returncode == 0:
            print("queue: main already has these statuses")
            return 0
        git("commit", "-q", "-m", MSG)
        push = git("push", "-q", "origin", "HEAD:main", check=False)
        if push.returncode == 0:
            print(f"queue: saved on try {attempt}")
            return 0
        print(f"queue: push rejected on try {attempt} (main moved); retrying\n{push.stderr.strip()[:300]}")
        time.sleep(5 * attempt)
    print("queue: COULD NOT SAVE after 5 tries. Posted items may be posted again; check content/social_queue.json.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
