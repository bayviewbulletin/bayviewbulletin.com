"""scripts/fb_queue_save.py: the Facebook workflow's queue save never loses a "published" status (Dec. 7, 2026).

The race it fixes: the workflow posted Stories, the daily run pushed its own queue change meanwhile, the old
`git pull --rebase` hit a conflict, the statuses were lost and the Stories were posted again on the next run.
"""
import json
import shutil
import subprocess

from conftest import ROOT, load_script

q = load_script("fb_queue_save")


def e(id_, status="queued", **kw):
    return {"id": id_, "kind": "story", "status": status, **kw}


def test_changed_entries_finds_only_this_runs_changes():
    before = [e("a"), e("b"), e("c", "published", post_id="1")]
    after = [e("a", "published", post_id="9", done_at="t"), e("b"), e("c", "published", post_id="1")]
    assert q.changed_entries(before, after) == {"a": {"status": "published", "post_id": "9", "done_at": "t"}}


def test_merge_keeps_mains_new_entries_and_applies_statuses():
    main = [e("a"), e("new-from-daily-run")]
    out = q.merge(main, {"a": {"status": "published", "post_id": "9"}})
    assert out[0]["status"] == "published" and out[0]["post_id"] == "9"
    assert out[1] == e("new-from-daily-run")


def test_merge_never_downgrades_an_entry_main_already_finished():
    main = [e("a", "published", post_id="1")]
    out = q.merge(main, {"a": {"status": "error", "error": "x"}})
    assert out[0]["status"] == "published" and "error" not in out[0]


def test_merge_clears_a_stale_error_when_the_run_succeeds():
    main = [e("a")]
    main[0]["error"] = "old"
    out = q.merge(main, {"a": {"status": "published", "post_id": "2"}})
    assert "error" not in out[0] and out[0]["status"] == "published"


def git(cwd, *args):
    return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True).stdout


def test_save_survives_a_concurrent_push_to_the_queue(tmp_path):
    """End to end with real git: the daily run edits the same file after the workflow checked out main."""
    origin = tmp_path / "origin.git"
    seed = tmp_path / "seed"
    git(tmp_path, "init", "-q", "--bare", "-b", "main", str(origin))
    (seed / "content").mkdir(parents=True)
    (seed / "scripts").mkdir()
    shutil.copy(ROOT / "scripts" / "fb_queue_save.py", seed / "scripts")
    qf = seed / "content" / "social_queue.json"
    qf.write_text(json.dumps([e("s1"), e("s2")], indent=2) + "\n")
    git(seed, "init", "-q", "-b", "main")
    git(seed, "-c", "user.name=t", "-c", "user.email=t@t", "add", ".")
    git(seed, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "seed")
    git(seed, "remote", "add", "origin", str(origin))
    git(seed, "push", "-q", "origin", "main")

    runner = tmp_path / "runner"   # the Actions checkout
    git(tmp_path, "clone", "-q", str(origin), str(runner))
    daily = tmp_path / "daily"     # the daily run, pushing while the workflow works
    git(tmp_path, "clone", "-q", str(origin), str(daily))

    # Workflow publishes both Stories (working-tree change only).
    rq = runner / "content" / "social_queue.json"
    rq.write_text(json.dumps([e("s1", "published", post_id="111"), e("s2", "published", post_id="222")], indent=2) + "\n")
    # Meanwhile the daily run appends tomorrow's entry and reformats the file, then pushes.
    dq = daily / "content" / "social_queue.json"
    dq.write_text(json.dumps([e("s1"), e("s2"), e("tomorrow")], indent=1) + "\n")
    git(daily, "-c", "user.name=d", "-c", "user.email=d@d", "commit", "-qam", "daily run")
    git(daily, "push", "-q", "origin", "main")

    r = subprocess.run(["python3", "scripts/fb_queue_save.py"], cwd=runner, capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr

    check = tmp_path / "check"
    git(tmp_path, "clone", "-q", str(origin), str(check))
    final = {x["id"]: x for x in json.loads((check / "content" / "social_queue.json").read_text())}
    assert final["s1"]["status"] == "published" and final["s1"]["post_id"] == "111"
    assert final["s2"]["status"] == "published" and final["s2"]["post_id"] == "222"
    assert final["tomorrow"]["status"] == "queued"   # the daily run's change survived too
