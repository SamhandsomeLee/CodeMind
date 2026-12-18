"""CodeMind v0.1: one user profile, one learning record per Git worktree."""
import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
ABILITIES = ("explain", "predict", "locate", "design", "implement")


def git(root, *args, optional=False):
    run = subprocess.run(["git", "--no-optional-locks", "-C", str(root), *args],
                         stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    if run.returncode and not optional:
        raise ValueError("Not a readable Git worktree. Pass --repo PATH.")
    return os.fsdecode(run.stdout).rstrip("\r\n")


def location(repo):
    root = Path(git(repo, "rev-parse", "--show-toplevel")).resolve(strict=True)
    home = Path(os.getenv("CODEMIND_HOME") or Path.home() / ".codemind").expanduser()
    if not home.is_absolute():
        raise ValueError("CODEMIND_HOME must be absolute.")
    base = (home / "v1").resolve()
    key = hashlib.sha256(os.fsencode(os.path.normcase(str(root)))).hexdigest()[:24]
    record = base / "projects" / (key + ".json")
    profile = base / "profile.json"
    for path in (profile, record):
        if path.resolve().is_relative_to(root) or path.is_symlink() or path.parent.is_symlink():
            raise ValueError("Choose a private state directory outside the project.")
    return root, record, profile


@contextmanager
def locked(path):
    """Kernel locks are released even after abrupt process exit."""
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    lock = path.with_suffix(".lock")
    if lock.is_symlink():
        raise ValueError("Unexpected lock symlink.")
    with lock.open("a+b") as stream:
        if os.name == "nt":
            import msvcrt
            if not stream.seek(0, os.SEEK_END):
                stream.write(b"0")
                stream.flush()
            stream.seek(0)
            msvcrt.locking(stream.fileno(), msvcrt.LK_LOCK, 1)
        else:
            import fcntl
            fcntl.flock(stream, fcntl.LOCK_EX)
        yield


def read(path, default):
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return default
    if (not isinstance(value, dict) or type(value.get("schema")) is not int
            or value["schema"] != 1 or not default.keys() <= value.keys()
            or type(value["revision"]) is not int or value["revision"] < 0):
        raise ValueError("Unsupported or incomplete state. Original file preserved.")
    if "preferences" in default:
        if not isinstance(value["preferences"], dict):
            raise ValueError("Invalid preference data.")
    else:
        box, topics = value["inbox"], value["topics"]
        if (not isinstance(box, dict) or not isinstance(topics, dict) or
                not isinstance(value["baseline"], (dict, type(None))) or
                not isinstance(box.get("paths", []), list)):
            raise ValueError("Invalid project data.")
        for topic in topics.values():
            if (not isinstance(topic, dict) or not isinstance(topic.get("verified"), dict)
                    or not isinstance(topic.get("gaps"), dict)
                    or not isinstance(topic.get("review"), list)
                    or not isinstance(topic.get("question", {}), dict)
                    or any(not isinstance(proof, dict) for proof in topic["verified"].values())):
                raise ValueError("Invalid topic data.")
    return value


def save(path, value):
    value["revision"] += 1
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".cm-")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(value, stream, ensure_ascii=True, indent=2, sort_keys=True)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(tmp, path)
    finally:
        Path(tmp).unlink(missing_ok=True)


def text(arg):
    arg = arg.strip()
    if not arg or len(arg) > 420 or not arg.isprintable():
        raise ValueError("Use a single line of 1–420 printable characters.")
    return arg


def topic_id(arg):
    if not re.fullmatch(r"[a-z0-9][a-z0-9._-]{0,63}", arg):
        raise ValueError("Use a short stable topic ID like result-delivery.")
    return arg


def parser():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--repo", default=".", help="Path within the target Git worktree")
    sub = cli.add_subparsers(dest="command", required=True)
    show = sub.add_parser("show", help="Read the map or a topic without creating files")
    show.add_argument("topic", nargs="?", type=topic_id)
    show.add_argument("--all", action="store_true")
    sub.add_parser("scan", help="Observer only: compare Git state and queue changed paths")
    for command in ("profile", "map", "teach", "ask", "grade", "triage", "ack"):
        cmd = sub.add_parser(command)
        cmd.add_argument("--expect", type=int, required=True, help="Current revision from show")
        if command in ("teach", "ask", "grade", "ack"):
            cmd.add_argument("topic", type=topic_id)
        if command == "profile":
            cmd.add_argument("field", choices=("background", "style", "goal"))
            cmd.add_argument("value", type=text, help="Short preference, or - to remove")
        if command == "map":
            cmd.add_argument("--add", action="append", nargs=2, required=True,
                             metavar=("TOPIC", "LABEL"))
        if command == "teach":
            cmd.add_argument("summary", type=text)
            cmd.add_argument("anchor", type=text)
            cmd.add_argument("next", type=text)
        if command == "ask":
            cmd.add_argument("ability", choices=ABILITIES)
            cmd.add_argument("question", type=text)
            cmd.add_argument("anchor", type=text)
            cmd.add_argument("--replace", action="store_true")
        if command == "grade":
            cmd.add_argument("result", choices=("pass", "gap", "guided", "skip"))
            cmd.add_argument("evidence", type=text)
            cmd.add_argument("next", type=text)
            cmd.add_argument("--verification", type=text, help="Observed implementation and test outcome")
        if command == "triage":
            group = cmd.add_mutually_exclusive_group(required=True)
            group.add_argument("--impact", action="append", nargs=2, metavar=("TOPIC", "CHANGE"))
            group.add_argument("--ignore", type=text, help="Why nothing here affects understanding")
        if command == "ack":
            cmd.add_argument("reason", type=text)
    return cli


def check_revision(data, expected):
    if data["revision"] != expected:
        raise ValueError("State changed. Run show again and reconcile before retrying.")


def get_topic(state, key):
    return state["topics"].setdefault(key, {"verified": {}, "review": [], "gaps": {}})


def invalidate(topic, note):
    if note not in topic["review"]:
        topic["review"].append(note)
    for proof in topic["verified"].values():
        proof["recheck"] = True
    if "question" in topic:
        topic["question"]["recheck"] = True


def change(state, args, stamp):
    command = args.command
    if command == "map":
        for key, label in args.add:
            get_topic(state, topic_id(key))["label"] = text(label)
        return
    if command == "triage":
        if not state["inbox"]:
            raise ValueError("No pending scan to triage.")
        for key, note in args.impact or []:
            invalidate(get_topic(state, topic_id(key)), text(note))
        state["last_triage"] = dict(stamp, ignored=args.ignore, impacts=args.impact)
        state["inbox"] = {}
        return
    topic = get_topic(state, args.topic)
    if command == "teach":
        topic["lesson"] = dict(stamp, summary=args.summary, anchor=args.anchor)
        topic["next"] = args.next
    elif command == "ask":
        if "question" in topic and not args.replace:
            raise ValueError("Unanswered question. Resume it or explicitly replace it.")
        topic["question"] = dict(stamp, ability=args.ability, prompt=args.question, anchor=args.anchor)
    elif command == "grade":
        q = topic.get("question")
        if not q or q.get("recheck"):
            raise ValueError("Missing or outdated question. Check the source and ask again.")
        if (q["head"], q["branch"]) != (stamp["head"], stamp["branch"]):
            raise ValueError("Version changed. Verify the question before replacing it.")
        ability = q["ability"]
        if args.result == "pass" and ability == "implement" and not args.verification:
            raise ValueError("An implementation needs a verified change and test result.")
        attempt = dict(stamp, ability=ability, anchor=q["anchor"], result=args.result,
                       evidence=args.evidence, verification=args.verification)
        if args.result == "pass":
            topic["verified"][ability] = attempt
            topic["gaps"].pop(ability, None)
        elif args.result in ("gap", "guided"):
            topic["gaps"][ability] = args.evidence
            if ability in topic["verified"]:
                topic["verified"][ability]["recheck"] = True
        topic["last_attempt"] = attempt
        topic["next"] = args.next
        del topic["question"]
    elif command == "ack":
        if not topic["review"]:
            raise ValueError("Nothing to acknowledge.")
        topic["last_ack"] = dict(stamp, reason=args.reason, changes=topic["review"])
        topic["review"] = []
    state["focus"] = args.topic


def observe(root, state):
    if not Path(__file__).with_name("worktree.py").is_file():
        raise ValueError("Use the project-observer copy of codemind.py to scan.")
    from worktree import scan
    new, report = scan(root, state["baseline"])
    status = report["status"]
    if status in ("unstable", "unchanged"):
        return report, False
    state["baseline"] = new
    if status in ("changed", "rebase"):
        box = state["inbox"]
        box.setdefault("from_head", report["old_head"])
        box["to_head"] = report["head"]
        box["paths"] = sorted(set(box.get("paths", [])) | set(report["paths"]))
        if status == "rebase":
            box["discontinuity"] = True
            for topic in state["topics"].values():
                invalidate(topic, "Branch or history changed. Recheck source anchors.")
    return report, True


def view(state, args):
    data = {k: v for k, v in state.items() if k != "baseline"}
    data["observed_head"] = (state["baseline"] or {}).get("head")
    if args.topic:
        if args.topic not in data["topics"]:
            raise ValueError("Unknown topic. Run show to see the map.")
        data["topics"] = {args.topic: data["topics"][args.topic]}
    elif not args.all:
        data["topics"] = {
            k: {"label": t.get("label"),
                "current": [a for a, p in t["verified"].items() if not p.get("recheck")],
                "recheck": [a for a, p in t["verified"].items() if p.get("recheck")],
                "gaps": list(t["gaps"]), "review": len(t["review"]),
                "pending": "question" in t, "next": t.get("next")}
            for k, t in data["topics"].items()}
        if data["inbox"]:
            data["inbox"] = dict(data["inbox"], paths=len(data["inbox"]["paths"]))
    return data


def execute(args):
    root, path, profile_file = location(args.repo)
    preferences = {"schema": 1, "revision": 0, "preferences": {}}
    initial = {"schema": 1, "revision": 0, "topics": {}, "focus": None,
               "inbox": {}, "baseline": None}
    if args.command == "profile":
        with locked(profile_file):
            profile = read(profile_file, preferences)
            check_revision(profile, args.expect)
            if args.value == "-":
                profile["preferences"].pop(args.field, None)
            else:
                profile["preferences"][args.field] = args.value
            save(profile_file, profile)
            return {"profile_revision": profile["revision"]}
    if args.command == "show":
        result = view(read(path, initial), args)
        result.update(project=path.stem, profile=read(profile_file, preferences),
                      head=git(root, "rev-parse", "--verify", "HEAD", optional=True) or None,
                      branch=git(root, "symbolic-ref", "--short", "-q", "HEAD", optional=True) or None)
        return result
    with locked(path):
        state = read(path, initial)
        dirty = True
        response = {}
        if args.command == "scan":
            response, dirty = observe(root, state)
        else:
            check_revision(state, args.expect)
            stamp = {"at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                     "head": git(root, "rev-parse", "--verify", "HEAD", optional=True) or None,
                     "branch": git(root, "symbolic-ref", "--short", "-q", "HEAD", optional=True) or None}
            change(state, args, stamp)
        if dirty:
            save(path, state)
        return dict(response, revision=state["revision"], inbox=state["inbox"])


if __name__ == "__main__":
    try:
        output = execute(parser().parse_args())
        sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")
        print(json.dumps(output, ensure_ascii=False, indent=2))
    except (OSError, ValueError, TypeError, KeyError, ImportError, AttributeError) as exc:
        sys.exit("CodeMind: " + str(exc))
