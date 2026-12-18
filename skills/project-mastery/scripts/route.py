"""Select one CodeMind workflow. Nothing here evaluates a learner's answer."""
import argparse
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
import codemind as cm
import development
from stage import detect

INTENTS = ("auto", "answer", "practice", "teach", "sync", "progress", "finish")


def choose(state, intent="auto", topic=None, scan_status="skipped"):
    """Return the next skill, action and topic. Pure given a snapshot and intent."""
    topics = state["topics"]
    focus = state.get("focus")
    if topic and topic not in topics:
        raise ValueError("Unknown topic. Read the map or omit --topic.")
    keys = sorted(topics, key=lambda k: k != focus)
    selected = [topic] if topic else keys

    def first(test):
        return next((k for k in selected if test(topics[k])), None)

    def pending_action(key):
        q = topics[key]["question"]
        if (q.get("recheck") or q["head"] != state["head"] or q["branch"] != state["branch"]):
            return "revalidate"
        return "evaluate" if intent == "answer" else "resume"

    if intent == "progress":
        return "mentor", "progress", topic or focus
    if scan_status == "unstable":
        return "observer", "unstable", None
    if state["inbox"]:
        return "observer", "triage", None
    stage = state.get("development", {}).get("stage")
    pending = first(lambda t: t.get("question"))
    refresh = first(lambda t: t.get("decision", {}).get("recheck"))
    if pending and intent not in ("sync", "finish", "teach"):
        # Never strand a learner's answer behind an unrelated design review.
        refresh = pending if topics[pending].get("decision", {}).get("recheck") else None
    if refresh and intent not in ("finish", "teach"):
        return "mentor", "compare-decision", refresh
    if intent == "sync":
        return "observer", "report", first(lambda t: t["review"])
    if intent == "finish":
        return "mentor", "checkpoint", topic or focus
    if intent == "teach":
        return "mentor", "explain", topic or focus

    if pending:
        return "challenge", pending_action(pending), pending
    if intent == "answer":
        return "mentor", "unmatched-answer", topic or focus
    if not topics:
        start = {"empty": "discover-goal", "planning": "plan-and-start",
                 "scaffold": "trace-boundary"}
        return "mentor", start.get(stage, "map-and-start"), None

    review = first(lambda t: t["review"])
    gap = first(lambda t: t["gaps"])
    stale = first(lambda t: any(p.get("recheck") for p in t["verified"].values()))
    if intent == "practice":
        return "challenge", "exercise", topic or review or gap or stale or focus
    if review:
        return "mentor", "reconcile", review
    if gap:
        t = topics[gap]
        # After a worked example, try a *different* case before recording mastery.
        taught = t.get("lesson", {}).get("at", "")
        attempt = t.get("last_attempt", {}).get("at", "")
        if taught and taught > attempt:
            return "challenge", "transfer", gap
        return "mentor", "repair", gap
    if stale:
        return "challenge", "transfer", stale
    if stage == "implementation":
        link = first(lambda t: t.get("decision", {}).get("status") in ("aligned", "diverged")
                     and t["decision"]["target"] not in t["verified"]
                     and t.get("last_attempt", {}).get("result") != "skip")
        if link:
            return "challenge", "exercise", link
    active = topic or focus
    if active and active in topics:
        t = topics[active]
        if "lesson" in t and not t["verified"] and t.get("last_attempt", {}).get("result") != "skip":
            return "challenge", "exercise", active
    untouched = first(lambda t: not t.get("lesson") and not t["verified"] and not t.get("last_attempt"))
    # Let the model choose the high-value unvisited slice using the code and map.
    if untouched:
        return "mentor", "next-slice", topic
    return "mentor", "coverage", topic or focus


def run(args):
    def invoke(*words):
        return cm.execute(cm.parser().parse_args(["--repo", args.repo, *words]))

    try:
        state = invoke("show", "--all")
    except (FileNotFoundError, ValueError) as error:
        root = Path(args.repo).resolve(strict=True)
        if (not root.is_dir() or any((parent / ".git").exists() for parent in (root, *root.parents))
                or not (isinstance(error, FileNotFoundError)
                        or str(error).startswith("Not a readable Git worktree"))):
            raise
        # A pre-Git project has no stable identity. Do not initialize or save anything.
        signals = detect(root, loose=True)
        state = dict(development=dict(stage=signals.pop("stage"), signals=signals),
                     topics={}, inbox={})
        role, action, _ = choose(state, args.intent)
        return dict(development.context(state), scan="no-git", persistent=False,
                    skill="project-" + role, workflow="references/" + role + ".md",
                    action=action, intent=args.intent, topic=None, topics=0, revision=None)
    if args.topic and args.topic not in state["topics"]:
        raise ValueError("Unknown topic. Read the map or omit --topic.")
    scan_status = "skipped"
    if not args.peek and args.intent != "progress":
        scan = development.observe(args.repo)
        scan_status = scan["status"]
        state = invoke("show", "--all")
        if (state["head"], state["branch"]) != (scan["head"], scan["branch"]):
            scan_status = "unstable"

    if "development" not in state and args.peek:
        # A first ephemeral visit can still use the same evidence without saving it.
        signals = detect(cm.location(args.repo)[0])
        state["development"] = dict(stage=signals.pop("stage"), signals=signals)
    role, action, key = choose(state, args.intent, args.topic, scan_status)
    question = state["topics"].get(key, {}).get("question") if key else None
    inbox = state["inbox"]
    result = {k: state[k] for k in ("project", "revision", "head", "branch", "focus")}
    result.update(development.context(state))
    result.update(skill="project-" + role, workflow="references/" + role + ".md",
                  action=action, topic=key, scan=scan_status, intent=args.intent,
                  pending_paths=len(inbox.get("paths", [])),
                  discontinuity=bool(inbox.get("discontinuity")), topics=len(state["topics"]))
    if question and action in ("resume", "evaluate", "revalidate"):
        result["question"] = question["prompt"]
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", default=".")
    parser.add_argument("--intent", choices=INTENTS, default="auto")
    parser.add_argument("--topic", type=cm.topic_id, help="Only when the learner names a known topic")
    parser.add_argument("--peek", action="store_true", help="No scan or writes. Use after triage too.")
    try:
        data = run(parser.parse_args())
        sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")
        print(json.dumps(data, ensure_ascii=False, indent=2))
    except (OSError, ValueError, TypeError, KeyError, ImportError, AttributeError) as exc:
        sys.exit("CodeMind: " + str(exc))


if __name__ == "__main__":
    main()
