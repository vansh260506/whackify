#!/usr/bin/env python3
"""commit-msg hook: reject messages that don't follow `<prefix>: <description>`."""
import re, sys

PAT = re.compile(r"^(whack|unbreak|polish|brainwave|experiment|blueprint|scribble|tune|checkpoint): \S.*")


def main():
    with open(sys.argv[1]) as f:
        lines = f.read().splitlines()
    first = next((l for l in lines if l.strip() and not l.startswith("#")), "")
    if first.startswith(("Merge", "Revert", "fixup!", "squash!")) or PAT.match(first):
        return 0
    print("\nCommit message must look like:  <prefix>: <description>\n"
          "prefixes: whack unbreak polish brainwave experiment blueprint scribble tune checkpoint\n"
          "e.g.  unbreak: resolve API timeout issue\n")
    return 1


if __name__ == "__main__":
    sys.exit(main())
