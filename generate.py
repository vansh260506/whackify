#!/usr/bin/env python3
"""Generate/refresh a project-specific README. Run from the repo root."""
import json, os, re, sys, urllib.request

ROOT = os.getcwd()
NAME = os.path.basename(ROOT)
START, END = "<!-- whack:start -->", "<!-- whack:end -->"
SKIP = {"node_modules", "venv", ".venv", "__pycache__", "dist", "build"}
CODE = (".py", ".js", ".jsx", ".ts", ".tsx", ".java", ".go", ".rs", ".ipynb", ".cpp", ".c", ".kt", ".rb", ".php")
LABELS = {"ai_ml": "AI / Machine Learning", "fintech": "Fintech", "web_app": "Web Application",
          "dev_tool": "Developer Tool", "generic": "Software"}


def read(path, limit=4000):
    try:
        with open(os.path.join(ROOT, path), encoding="utf-8", errors="replace") as f:
            return f.read(limit)
    except OSError:
        return ""


def list_files():
    out = []
    for d, dirs, files in os.walk(ROOT):
        dirs[:] = [x for x in dirs if x not in SKIP and not x.startswith(".")]
        out += [os.path.relpath(os.path.join(d, f), ROOT) for f in files]
        if len(out) > 400:
            break
    return sorted(out)[:400]


def problem_statement():
    for n in ("PROBLEM_STATEMENT.md", "problem_statement.md", "PROBLEM.md",
              "docs/problem_statement.md", ".github/PROBLEM_STATEMENT.md"):
        t = read(n, 6000)
        if t.strip():
            return t
    return ""


SIGNALS = {
    "fintech": ["stripe", "razorpay", "paypal", "payment", "transaction", "ledger", "upi", "wallet", "invoice", "plaid"],
    "ai_ml": ["torch", "tensorflow", "keras", "sklearn", "transformers", "xgboost", "pandas", "numpy", "opencv", "langchain", "openai", "anthropic"],
    "dev_tool": ["argparse", "click", "typer", "commander", "yargs", "cobra", "console_scripts", "pre-commit", "entry_points", "cli"],
    "web_app": ["react", "flask", "django", "fastapi", "express", "vue", "angular", "svelte", "streamlit", "routes"],
}
FRAMEWORKS = ["react", "flask", "django", "fastapi", "express", "vue", "angular", "svelte", "torch", "tensorflow",
              "keras", "scikit-learn", "pandas", "numpy", "opencv", "stripe", "razorpay", "tailwindcss", "mongodb",
              "mongoose", "sqlalchemy", "postgres", "firebase", "docker", "streamlit", "langchain"]
LANGS = {".py": "Python", ".js": "JavaScript", ".jsx": "JavaScript", ".ts": "TypeScript", ".tsx": "TypeScript",
         ".java": "Java", ".go": "Go", ".rs": "Rust", ".cpp": "C++", ".ipynb": "Jupyter Notebook", ".kt": "Kotlin"}


def build_context():
    files = list_files()
    deps = ""
    for n in ("requirements.txt", "pyproject.toml", "package.json", "Pipfile", "go.mod", "Cargo.toml", "environment.yml"):
        if n in files:
            deps += "\n" + read(n, 3000)
    deps = deps.lower()
    blob, imports, samples = "", "", []
    for f in files:
        if f.endswith(CODE):
            t = read(f, 3000)
            blob += "\n" + t.lower()
            imports += "\n" + "\n".join(l for l in t.lower().splitlines()
                                         if re.match(r"\s*(import |from \S+ import |.*require\()", l))
            if len(samples) < 8:
                samples.append(f"--- {f}\n{t[:1500]}")
        if len(blob) > 200000:
            break
    ps = problem_statement()
    tech_text = deps + imports                      # libraries really used (not just mentioned)
    scores = {}
    for t, words in SIGNALS.items():
        sc = 0
        for w in words:
            pat = r"\b" + re.escape(w) + r"\b"
            if re.search(pat, tech_text) or (t == "fintech" and re.search(pat, " ".join(files).lower())):
                sc += 1
            if re.search(pat, ps.lower()):
                sc += 2
        scores[t] = sc
    if ".pre-commit-hooks.yaml" in files or "action.yml" in files:
        scores["dev_tool"] += 3
    best = max(scores.values())
    ptype = next((t for t in ("fintech", "ai_ml", "dev_tool", "web_app") if scores[t] == best), "generic") if best else "generic"
    langs = sorted({LANGS[os.path.splitext(f)[1]] for f in files if os.path.splitext(f)[1] in LANGS})
    fw = [x for x in FRAMEWORKS if re.search(r"\b" + re.escape(x) + r"\b", tech_text)]
    return {"files": files, "deps": deps, "blob": blob, "ps": ps, "type": ptype, "langs": langs,
            "frameworks": fw, "samples": "\n".join(samples), "name": NAME}


# ---------- rule-based section builders (return "" when there is no evidence) ----------
def sec_overview(c):
    paras = [p.strip() for p in re.split(r"\n\s*\n", c["ps"]) if p.strip() and not p.strip().startswith("#")]
    return "\n\n".join(paras[:2])[:900] or f"{c['name']} is a {LABELS[c['type']].lower()} project."


def sec_tech(c):
    items = c["langs"] + [x.title() for x in c["frameworks"]]
    return "\n".join(f"- {i}" for i in items)


def sec_structure(c):
    tops = sorted({f.split(os.sep)[0] + ("/" if os.sep in f else "") for f in c["files"]})
    return "```\n" + "\n".join(tops[:25]) + "\n```"


def sec_install(c):
    f, steps = c["files"], []
    if "requirements.txt" in f:
        steps.append("pip install -r requirements.txt")
    elif "pyproject.toml" in f:
        steps.append("pip install .")
    if "package.json" in f:
        steps.append("npm install")
    if "go.mod" in f:
        steps.append("go mod download")
    if "Cargo.toml" in f:
        steps.append("cargo build")
    if not steps:
        return ""
    return "```bash\ngit clone <repo-url>\ncd %s\n%s\n```" % (c["name"], "\n".join(steps))


def sec_usage(c):
    cmds = []
    try:
        scripts = json.loads(read("package.json", 20000)).get("scripts", {})
        cmds += [f"npm run {k}" for k in ("dev", "start", "build", "test") if k in scripts]
    except ValueError:
        pass
    cmds += [f"python {e}" for e in ("app.py", "main.py") if e in c["files"]]
    if "manage.py" in c["files"]:
        cmds.append("python manage.py runserver")
    return "```bash\n" + "\n".join(cmds) + "\n```" if cmds else ""


def _paths(c, pat, limit=12):
    return [f for f in c["files"] if re.search(pat, f, re.I)][:limit]


def sec_models(c):
    m = _paths(c, r"(model|train|predict|classif|\.ipynb$|\.pt$|\.pth$|\.h5$|\.onnx$)")
    return "\n".join(f"- `{x}`" for x in m)


def sec_datasets(c):
    m = _paths(c, r"(\.csv$|\.parquet$|(^|/)data(sets?)?/)")
    return "\n".join(f"- `{x}`" for x in m)


def sec_metrics(c):
    found = sorted(set(re.findall(r"\b(accuracy|precision|recall|f1|auc|roc|rmse|mae|mse|bleu|r2)\b", c["blob"])))
    return "Metrics referenced in the code: " + ", ".join(found) + "." if found else ""


def sec_txn(c):
    m = _paths(c, r"(payment|transaction|ledger|wallet|checkout|invoice|billing)")
    return "Transaction-related modules:\n" + "\n".join(f"- `{x}`" for x in m) if m else ""


def sec_security(c):
    kws = ["jwt", "bcrypt", "oauth", "encrypt", "hash", "csrf", "https", "otp", "2fa", "rate limit"]
    found = [k for k in kws if k in c["blob"] or k in c["deps"]]
    return "Security-related mechanisms found in the code: " + ", ".join(found) + "." if found else ""


def sec_features(c):
    routes = re.findall(r"""\.(?:route|get|post|put|delete)\(\s*['"](/[^'"]*)['"]""", c["blob"])
    pages = [os.path.splitext(os.path.basename(p))[0] for p in _paths(c, r"(pages|views|screens)/", 15)]
    items = [f"`{r}` endpoint" for r in dict.fromkeys(routes)][:12] + [f"{p} page" for p in pages]
    return "\n".join(f"- {i}" for i in items)


def sec_arch(c):
    tops = sorted({f.split(os.sep)[0] for f in c["files"] if os.sep in f})
    fw = ", ".join(x.title() for x in c["frameworks"])
    parts = []
    if fw:
        parts.append(f"Built with {fw}.")
    if tops:
        parts.append("Main directories: " + ", ".join(f"`{t}/`" for t in tops[:10]) + ".")
    return " ".join(parts)


def sec_commands(c):
    cmds = re.findall(r"add_parser\(\s*['\"]([\w-]+)", c["blob"]) + re.findall(r"\.command\(\s*['\"]([\w-]+)", c["blob"])
    try:
        bins = json.loads(read("package.json", 20000)).get("bin", {})
        cmds += list(bins) if isinstance(bins, dict) else []
    except ValueError:
        pass
    cmds += re.findall(r"^([\w-]+)\s*=\s*['\"][\w.]+:[\w]+['\"]", read("pyproject.toml", 6000), re.M)
    return "\n".join(f"- `{x}`" for x in dict.fromkeys(cmds))


def sec_integr(c):
    m = _paths(c, r"(^\.pre-commit|\.github/workflows/|Dockerfile|docker-compose)", 10)
    return "\n".join(f"- `{x}`" for x in m)


SECTIONS = {
    "ai_ml": [("Overview", sec_overview), ("Models", sec_models), ("Datasets", sec_datasets),
              ("Evaluation Metrics", sec_metrics), ("Tech Stack", sec_tech),
              ("Installation", sec_install), ("Usage", sec_usage)],
    "fintech": [("Overview & Use Case", sec_overview), ("Transaction Workflow", sec_txn),
                ("Security Considerations", sec_security), ("Tech Stack", sec_tech),
                ("Installation", sec_install), ("Usage", sec_usage)],
    "web_app": [("Overview", sec_overview), ("Features", sec_features), ("Architecture", sec_arch),
                ("Tech Stack", sec_tech), ("Installation", sec_install), ("Usage", sec_usage)],
    "dev_tool": [("Overview", sec_overview), ("Installation", sec_install), ("Commands", sec_commands),
                 ("Integrations", sec_integr), ("Usage", sec_usage)],
    "generic": [("Overview", sec_overview), ("Tech Stack", sec_tech), ("Project Structure", sec_structure),
                ("Installation", sec_install), ("Usage", sec_usage)],
}


def rule_based(c):
    out = []
    for title, fn in SECTIONS[c["type"]]:
        body = fn(c).strip()
        if body:
            out.append(f"## {title}\n\n{body}")
    return "\n\n".join(out)


def llm_based(c):
    key = os.environ.get("ANTHROPIC_API_KEY")
    if not key:
        return None
    names = ", ".join(t for t, _ in SECTIONS[c["type"]])
    prompt = (f"You write README.md files. Detected project type: {LABELS[c['type']]}.\n"
              f"Write ONLY markdown using these H2 sections in this order (omit a section if the context has no evidence for it): {names}.\n"
              "Rules: use only facts supported by the context; never invent features, metrics or commands; "
              "be specific to THIS project, not generic. Do not write a title.\n\n"
              f"PROBLEM STATEMENT:\n{c['ps'][:4000]}\n\nFILES:\n" + "\n".join(c["files"][:150]) +
              f"\n\nDEPENDENCIES:\n{c['deps'][:3000]}\n\nCODE SAMPLES:\n{c['samples'][:12000]}")
    body = {"model": os.environ.get("WHACK_MODEL", "claude-sonnet-5-5"), "max_tokens": 2500,
            "messages": [{"role": "user", "content": prompt}]}
    req = urllib.request.Request("https://api.anthropic.com/v1/messages", data=json.dumps(body).encode(),
                                 headers={"x-api-key": key, "anthropic-version": "2023-06-01",
                                          "content-type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=90) as r:
            return json.load(r)["content"][0]["text"].strip()
    except Exception as e:
        print("LLM unavailable, using rule-based README:", e, file=sys.stderr)
        return None


def merge(existing, block):
    wrapped = f"{START}\n{block}\n{END}"
    if START in existing and END in existing:       # refresh only our block, keep human text
        return re.sub(re.escape(START) + r".*?" + re.escape(END), lambda m: wrapped, existing, flags=re.S)
    if existing.strip():                            # first run: keep old docs below ours
        return wrapped + "\n\n---\n\n" + existing
    return wrapped + "\n"


def main():
    c = build_context()
    body = llm_based(c) or rule_based(c)
    stack = ", ".join(c["langs"] + [x.title() for x in c["frameworks"]][:5])
    header = f"# {c['name']}\n\n> **Category:** {LABELS[c['type']]}" + (f" · **Stack:** {stack}" if stack else "")
    new = merge(read("README.md", 200000), header + "\n\n" + body)
    with open(os.path.join(ROOT, "README.md"), "w", encoding="utf-8") as f:
        f.write(new)
    print(f"README.md written (type={c['type']})")


if __name__ == "__main__":
    main()
