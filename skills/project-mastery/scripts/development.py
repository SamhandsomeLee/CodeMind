"""Extend the v1 worktree record with optional, evidence-backed decisions."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
import codemind as cm
from stage import detect, _kind
from worktree import _included, _stamp, scan

STAGES = ("empty", "planning", "scaffold", "implementation")
STATUSES = ("planned", "uncertain", "aligned", "diverged")
INITIAL = {"schema": 1, "revision": 0, "topics": {}, "focus": None,
           "inbox": {}, "baseline": None}


def _read(path):
    data = cm.read(path, dict(INITIAL, topics={}, inbox={}))
    dev = data.get("development")
    if dev is not None and (not isinstance(dev, dict) or dev.get("stage") not in STAGES
                            or dev.get("origin") not in STAGES or dev.get("version") != 1):
        raise ValueError("Unsupported development record. Original preserved.")
    for topic in data["topics"].values():
        item = topic.get("decision")
        if item is not None and (not isinstance(item, dict) or item.get("status") not in STATUSES
                                or item.get("target") not in cm.ABILITIES
                                or not isinstance(item.get("basis"), str)):
            raise ValueError("Invalid decision record. Original preserved.")
    return data


def _signature(baseline):
    # A standalone observer may have advanced the baseline between visits.
    return hashlib.sha256(json.dumps(baseline, sort_keys=True).encode()).hexdigest()


def observe(repo):
    root, path, _ = cm.location(repo)
    with cm.locked(path):
        data = _read(path)
        report, changed = cm.observe(root, data)
        if report["status"] == "unstable":
            return report
        old = data.get("development", {})
        sig = _signature(data["baseline"])
        if old.get("signature") != sig:
            clues = detect(root)
            # The main agent can still be writing. Discard an inconsistent pair.
            if scan(root, data["baseline"])[1]["status"] != "unchanged":
                return dict(report, status="unstable")
            stage = clues.pop("stage")
            data["development"] = dict(version=1, origin=old.get("origin", stage),
                                       stage=stage, signals=clues, signature=sig)
            box = data["inbox"]
            paths = set(box.get("paths", []))
            new_code = any(_kind(name) == "sources" for name in paths)
            for topic in data["topics"].values():
                item = topic.get("decision")
                if not item:
                    continue
                anchors = {item.get(k, "").split("#", 1)[0] for k in ("basis", "source")}
                if (not box or box.get("discontinuity") or paths & anchors
                        or stage != old.get("stage")
                        or (new_code and item["status"] in ("planned", "uncertain"))):
                    item["recheck"] = True
            changed = True
        if changed:
            cm.save(path, data)
        return report


def context(state):
    """Compute attention from recorded evidence, never from lines of code."""
    dev = state.get("development", {})
    stage = dev.get("stage")
    counts = {s: 0 for s in (*STATUSES, "recheck")}
    waiting = []
    refresh = []
    for key, topic in state["topics"].items():
        item = topic.get("decision")
        if not item:
            continue
        status = "recheck" if item.get("recheck") else item["status"]
        counts[status] += 1
        if status == "recheck":
            refresh.append(key)
        elif status in ("diverged", "aligned"):
            proof = topic["verified"].get(item["target"])
            if not proof or proof.get("recheck") or topic["review"] or item["target"] in topic["gaps"]:
                waiting.append(key)
    return dict(stage=stage, origin=dev.get("origin"), signals=dev.get("signals", {}),
                mode=("existing" if stage == "implementation" else "new") if stage else None,
                decisions=counts, refresh=refresh, learning_gap=len(waiting),
                next_gap=next(iter(waiting), None))


def _check_anchor(root, value):
    name = value.split("#", 1)[0]
    if (not name or ".git" in Path(name).parts or Path(name).anchor or "\\" in name or ":" in name or
            not _included(name) or _stamp(root, name) is None):
        raise ValueError("Use an existing, regular worktree file as path#symbol.")


def record(root, data, args):
    dev = data["development"]
    if args.command == "correct":
        if dev["stage"] != args.stage:
            dev.update(stage=args.stage, reason=args.reason)
            for topic in data["topics"].values():
                if "decision" in topic:
                    topic["decision"]["recheck"] = True
            return True
        return False
    old = data["topics"].get(args.topic, {}).get("decision", {})
    # A deleted plan can be retained as historical evidence, never as a current fact.
    orphaned = args.status == "uncertain" and args.basis == old.get("basis")
    if args.basis != "user" and not orphaned:
        _check_anchor(root, args.basis)
    if args.status in ("aligned", "diverged"):
        if dev["stage"] != "implementation" or not args.actual or not args.source:
            raise ValueError("A comparison requires implementation, actual behavior and source.")
        _check_anchor(root, args.source)
        if _kind(args.source.split("#", 1)[0]) in {"tests", "manifests", "documents"}:
            raise ValueError("Reference implementation evidence, not only plans or tests.")
    elif args.actual or args.source:
        raise ValueError("Use only verified source evidence with aligned or diverged.")
    target = args.target or old.get("target", "locate")
    if args.source and target == "design" and old.get("status") in ("planned", "uncertain"):
        # Planning evidence cannot demonstrate navigation of newly delivered code.
        target = "locate"
    item = dict(status=args.status, expected=args.expected, basis=args.basis, target=target)
    if args.milestone or old.get("milestone"):
        item["milestone"] = args.milestone or old["milestone"]
    if args.source:
        item.update(source=args.source, actual=args.actual)
    topic = cm.get_topic(data, args.topic)
    if {k: v for k, v in old.items() if k not in ("at", "head")} == item:
        return False
    item.update(at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
                head=data["baseline"]["head"])
    if {item["status"], old.get("status")} == {"aligned", "diverged"}:
        # Also protect a pending answer when a standalone scan missed a dependency.
        if "question" in topic:
            topic["question"]["recheck"] = True
        for proof in topic["verified"].values():
            proof["recheck"] = True
    topic["decision"] = item
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", default=".")
    parser.add_argument("--expect", type=int, required=True)
    sub = parser.add_subparsers(dest="command", required=True)
    correct = sub.add_parser("correct", help="Refine stage for this snapshot with concrete evidence")
    correct.add_argument("stage", choices=STAGES)
    correct.add_argument("reason", type=cm.text)
    note = sub.add_parser("track", help="Link one intended behavior to its evidence")
    note.add_argument("topic", type=cm.topic_id)
    note.add_argument("status", choices=STATUSES)
    note.add_argument("expected", type=cm.text)
    note.add_argument("basis", type=cm.text)
    note.add_argument("--target", choices=cm.ABILITIES)
    note.add_argument("--milestone", type=cm.text)
    note.add_argument("--source", type=cm.text)
    note.add_argument("--actual", type=cm.text)
    args = parser.parse_args()
    root, path, _ = cm.location(args.repo)
    with cm.locked(path):
        data = _read(path)
        cm.check_revision(data, args.expect)
        if (not data.get("development") or data["inbox"]
                or _signature(data["baseline"]) != data["development"]["signature"]
                or scan(root, data["baseline"])[1]["status"] != "unchanged"):
            raise ValueError("Run the coordinator and resolve pending changes before recording.")
        if record(root, data, args):
            cm.save(path, data)
        print(json.dumps(dict(revision=data["revision"], **context(data))))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, TypeError, KeyError, ImportError, AttributeError) as error:
        sys.exit("CodeMind: " + str(error))
