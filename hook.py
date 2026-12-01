#!/usr/bin/env python3
"""prepare-commit-msg hook: classify staged changes, pre-fill the commit message."""
import json, os, sys, urllib.request

try:
    from whack.classifier import PREFIXES, staged_files, staged_diff, classify, rank, describe
except ImportError:                      # run directly as a script
    from classifier import PREFIXES, staged_files, staged_diff, classify, rank, describe


def tty_ask(prompt):
    """Talk to the developer even though git hooks have no stdin."""
    try:
        with open("/dev/tty", "r+") as t:
            t.write(prompt)
            t.flush()
            return t.readline().strip()
    except OSError:
        return None


def tty_say(msg):
    try:
        with open("/dev/tty", "w") as t:
            t.write(msg + "\n")
    except OSError:
        pass


def llm_describe(prefix, diff):
    """Optional: nicer description from Claude. Any failure -> None (fallback to rules)."""
    key = os.environ.get("ANTHROPIC_API_KEY")
    if not key:
        return None
    body = {"model": os.environ.get("WHACK_MODEL", "claude-haiku-5-5"), "max_tokens": 60,
            "messages": [{"role": "user", "content":
                          f"Write a git commit description for this '{prefix}' change: lowercase, imperative, "
                          f"max 60 chars, no prefix, no trailing period. Reply with the description only.\n\n{diff[:6000]}"}]}
    req = urllib.request.Request("https://api.anthropic.com/v1/messages", data=json.dumps(body).encode(),
                                 headers={"x-api-key": key, "anthropic-version": "2023-06-01",
                                          "content-type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=8) as r:
            text = json.load(r)["content"][0]["text"].strip().splitlines()[0]
            return text.strip("\"`'. ")[:72] or None
    except Exception:
        return None


def main():
    msg_file = sys.argv[1]
    source = sys.argv[2] if len(sys.argv) > 2 else os.environ.get("PRE_COMMIT_COMMIT_MSG_SOURCE", "")
    if source in ("message", "merge", "squash", "commit"):   # -m given, merge, amend... leave alone
        return 0

    files, diff = staged_files(), staged_diff()
    if not files:
        return 0

    ranked = rank(classify(files, diff))
    nothing = not ranked
    if nothing:
        ranked = [("whack", 0)]
    ambiguous = nothing or (len(ranked) > 1 and ranked[1][1] >= 0.7 * ranked[0][1])
    mixed = sum(1 for _, v in ranked if v >= 2) >= 3
    choice = ranked[0][0]

    if mixed:
        tty_say("[whack] These changes look like several different kinds of work. "
                "Consider splitting them into separate commits (git reset, then git add -p).")
    if ambiguous:
        options = [p for p, _ in ranked[:3]] or ["whack"]
        tty_say("[whack] Not sure which category fits. Options:")
        for i, p in enumerate(options, 1):
            tty_say(f"   {i}) {p}")
        tty_say("   or type any other prefix name")
        ans = tty_ask(f"[whack] Pick [1-{len(options)}] (Enter = 1): ")
        if ans in PREFIXES:
            choice = ans
        elif ans and ans.isdigit() and 1 <= int(ans) <= len(options):
            choice = options[int(ans) - 1]
        else:
            choice = options[0]

    desc = llm_describe(choice, diff) or describe(choice, files, diff)
    help_text = ("# wHACKiest suggestion above. Edit it freely; save and close to approve, "
                 "empty the message to abort.\n# Prefixes: " + ", ".join(PREFIXES) + "\n")
    with open(msg_file) as f:
        existing = f.read()
    with open(msg_file, "w") as f:
        f.write(f"{choice}: {desc}\n\n{help_text}{existing}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
