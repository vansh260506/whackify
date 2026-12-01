import os, re, subprocess

PREFIXES = ["whack", "unbreak", "polish", "brainwave", "experiment",
            "blueprint", "scribble", "tune", "checkpoint"]

VERBS = {"whack": "add", "unbreak": "fix", "polish": "improve", "brainwave": "implement",
         "experiment": "prototype", "blueprint": "refactor", "scribble": "update docs for",
         "tune": "optimize", "checkpoint": "add tests for"}


def git(*args):
    return subprocess.check_output(["git", *args], text=True, errors="replace")


def staged_files():
    """[(status, path)] for everything staged."""
    files = []
    for line in git("diff", "--cached", "--name-status", "-M").splitlines():
        parts = line.split("\t")
        files.append((parts[0], parts[-1]))
    return files


def staged_diff():
    return git("diff", "--cached", "-U0", "-M")


def _hits(pattern, text, cap=3):
    return min(cap, len(re.findall(pattern, text, re.I | re.M)))


def classify(files, diff):
    """Return {prefix: score}. Higher = stronger evidence."""
    s = {p: 0 for p in PREFIXES}
    added = "\n".join(l[1:] for l in diff.splitlines() if l.startswith("+") and not l.startswith("+++"))
    removed = "\n".join(l[1:] for l in diff.splitlines() if l.startswith("-") and not l.startswith("---"))

    for status, path in files:
        p = path.lower()
        base = os.path.basename(p)
        if p.endswith((".md", ".rst", ".txt")) or p.startswith("docs/") or base in ("license", "readme"):
            s["scribble"] += 3
        elif re.search(r"(^|/)(tests?|__tests__)/|(^|/)test_|_test\.|\.(spec|test)\.", p):
            s["checkpoint"] += 3
        elif re.search(r"(^|/)(experiments?|prototypes?|poc|sandbox|scratch)/", p):
            s["experiment"] += 3
        elif p.endswith((".css", ".scss", ".sass", ".less", ".html", ".jsx", ".tsx", ".vue", ".svg")):
            s["polish"] += 2
        elif p.endswith((".ipynb", ".pt", ".pth", ".h5", ".onnx")) or re.search(r"(model|train|predict|dataset|classif)", p):
            s["brainwave"] += 3
        elif status == "A":
            s["whack"] += 2
        if status.startswith("R"):
            s["blueprint"] += 2

    s["brainwave"] += _hits(r"^\s*(import|from)\s+(torch|tensorflow|keras|sklearn|transformers|xgboost|openai|anthropic)", added)
    s["unbreak"] += _hits(r"\b(fix|fixes|bug|crash|exception|traceback|null|timeout|retry)\b", added)
    s["tune"] += _hits(r"\b(cache|lru_cache|optimi[sz]e|latency|speed|batch|vectori[sz]e|memoi[sz]e|profil)", added)
    s["whack"] += _hits(r"^\s*(async\s+)?(def|class|function)\s+\w+", added)

    a, r = len(added.splitlines()), len(removed.splitlines())
    if len(files) >= 3 and a > 20 and r > 20 and 0.6 <= a / max(r, 1) <= 1.6:
        s["blueprint"] += 2          # lots removed AND re-added -> restructuring
    return s


def rank(scores):
    return sorted(((p, v) for p, v in scores.items() if v > 0), key=lambda x: -x[1])


def describe(prefix, files, diff):
    """Rule-based description built from real function names / file names."""
    names = re.findall(r"^\+\s*(?:async\s+)?(?:def|class|function)\s+(\w+)", diff, re.M)
    stems = [os.path.splitext(os.path.basename(path))[0] for _, path in files]
    if names:
        subject = ", ".join(dict.fromkeys(names[:2]))
    else:
        subject = ", ".join(dict.fromkeys(stems[:2])) or "project files"
        if len(files) > 2:
            subject += f" and {len(files) - 2} more"
    return f"{VERBS[prefix]} {subject}"[:72]
