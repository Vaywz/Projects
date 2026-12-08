#!/usr/bin/env python3
"""Workflow routing and read-only design checks for AgentCore's specialized workflows.

Writes nothing, anywhere. Reads only the plugin's playbooks and a fixed list of configuration files at the top of
the project (never a walk of the repository), and the files a check names.

    python3 -I -B <skill dir>/scripts/workflows.py COMMAND ...

  list                              the playbooks: name, minimum mode, summary
  detect [--root DIR]               technologies from known configuration files, the project's own skills and rules,
                                    and MCP server names configured at project scope (names only, never values)
  suggest --text TEXT [--max N] [--root DIR] [--no-detect]
                                    the playbooks a task needs (at most N, default 2, never more than 3) and the stack
                                    notes of detected technologies those playbooks use; nothing for a plain task
  contrast FG BG [--min RATIO]      WCAG contrast ratio of two colours (#rgb, #rrggbb, rgb()); exit 1 below --min
  tokens FILE                       design tokens in a CSS/SCSS/LESS or JSON file, normalised, one per line
  tokens-diff A B [--only NAME ...] tokens missing on either side or with different values; exit 1 on a difference

Exit codes: 0 done; 1 a check found a difference or a value below the minimum; 2 a usage error.
"""
import argparse
import json
import math
import re
import sys
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1]
WORKFLOWS = SKILL / "references" / "workflows"
STACKS = SKILL / "references" / "stacks"
MAX_COMBINED = 3
READ_LIMIT = 256 * 1024  # bytes read from any one configuration file


def fail(msg, code=2):
    print(msg, file=sys.stderr)
    return code


# ---------- playbooks ----------

def frontmatter(path):
    text = path.read_text(encoding="utf-8")
    fields = {}
    if text.startswith("---"):
        end = text.find("\n---", 3)
        for line in text[3:end].splitlines():
            if ":" in line:
                k, v = line.split(":", 1)
                fields[k.strip()] = v.strip()
    return fields


def split_list(value):
    return [x.strip() for x in (value or "").split(",") if x.strip()]


def playbooks():
    out = []
    for p in sorted(WORKFLOWS.glob("*.md")):
        fm = frontmatter(p)
        out.append({"name": fm.get("name", p.stem), "title": fm.get("title", ""), "summary": fm.get("summary", ""),
                    "triggers": [t.lower() for t in split_list(fm.get("triggers"))],
                    "stacks": split_list(fm.get("stacks")), "min_mode": fm.get("min_mode", "standard"),
                    "variants": split_list(fm.get("variants")), "explicit": fm.get("explicit") == "true",
                    "path": str(p)})
    return out


def cmd_list():
    for w in playbooks():
        print("%-13s %-8s %s%s" % (w["name"], w["min_mode"], w["summary"],
                                   (" [variants: %s]" % ", ".join(w["variants"])) if w["variants"] else ""))
    return 0


# ---------- technology detection ----------

def read_small(path):
    try:
        if path.is_file():
            with open(path, "rb") as f:
                return f.read(READ_LIMIT).decode("utf-8", "replace")
    except OSError:
        pass
    return ""


def json_keys(text, *sections):
    try:
        data = json.loads(text)
    except ValueError:
        return set()
    keys = set()
    for s in sections:
        if isinstance(data.get(s), dict):
            keys |= {k.lower() for k in data[s]}
    return keys


def detect(root):
    root = Path(root).resolve()
    found = {}

    def add(name, evidence):
        found.setdefault(name, evidence)

    def exists(rel):
        return (root / rel).exists()

    composer = read_small(root / "composer.json")
    ckeys = json_keys(composer, "require", "require-dev")
    package = read_small(root / "package.json")
    pkeys = json_keys(package, "dependencies", "devDependencies", "peerDependencies")
    if composer:
        add("php", "composer.json")
    if exists("artisan") or "laravel/framework" in ckeys:
        add("php-laravel", "artisan" if exists("artisan") else "composer.json: laravel/framework")
    if exists("wp-config.php") or exists("wp-content") or {"johnpbloch/wordpress", "roots/wordpress"} & ckeys:
        add("wordpress", "wp-config.php / wp-content / composer.json")
    if exists("wp-content/plugins/woocommerce") or any("woocommerce" in k for k in ckeys):
        add("woocommerce", "wp-content/plugins/woocommerce or composer.json")
    if pkeys & {"react", "next", "@remix-run/react"}:
        add("react", "package.json: react")
    if "vue" in pkeys or "nuxt" in pkeys:
        add("vue", "package.json: vue")
    if any(k.startswith("@inertiajs/") for k in pkeys) or "inertiajs/inertia-laravel" in ckeys:
        add("inertia", "package.json/composer.json: inertia")
    if package:
        add("node", "package.json")
    if "@playwright/test" in pkeys or "playwright" in pkeys or exists("playwright.config.ts") \
            or exists("playwright.config.js"):
        add("playwright", "package.json or playwright.config")
    py = "\n".join(read_small(root / n) for n in ("pyproject.toml", "requirements.txt", "requirements-dev.txt"))
    if py.strip() or exists("setup.py"):
        add("python", "pyproject.toml / requirements.txt / setup.py")
    if exists("manage.py") or re.search(r"(?im)^\s*[\"']?django\b", py):
        add("django", "manage.py" if exists("manage.py") else "Python requirements: django")
    compose_names = ("docker-compose.yml", "docker-compose.yaml", "compose.yml", "compose.yaml")
    compose = "\n".join(read_small(root / n) for n in compose_names)
    if exists("Dockerfile") or compose.strip():
        add("docker", "Dockerfile / compose file")
    for d in ("nginx.conf", "nginx", "docker/nginx", ".docker/nginx", "deploy/nginx"):
        if exists(d):
            add("nginx", d)
            break
    for d in (".github/workflows", ".gitlab-ci.yml", "bitbucket-pipelines.yml", "Jenkinsfile", ".circleci",
              "azure-pipelines.yml"):
        if exists(d):
            add("ci-cd", d)
            break
    for d in ("database/migrations", "migrations", "alembic.ini", "prisma/schema.prisma", "schema.sql"):
        if exists(d):
            add("sql", d)
            break
    if "sql" not in found and re.search(r"(?i)\b(mysql|mariadb|postgres|postgresql)\b", compose):
        add("sql", "compose file: database service")
    units = [p.name for d in (root, root / "deploy") if d.is_dir() for p in d.glob("*.service")]
    for d in ("ansible.cfg", "deploy", "Procfile", "Vagrantfile"):
        if exists(d):
            add("linux-server", d)
            break
    if "linux-server" not in found and units:
        add("linux-server", units[0])

    claude = root / ".claude"
    skills = sorted(p.parent.name for p in (claude / "skills").glob("*/SKILL.md")) if claude.is_dir() else []
    rules = sorted(p.name for p in (claude / "rules").glob("*.md")) if claude.is_dir() else []
    mcp = []
    try:
        data = json.loads(read_small(root / ".mcp.json") or "{}")
        servers = data.get("mcpServers") if isinstance(data, dict) else None
        mcp = sorted(servers) if isinstance(servers, dict) else []
    except ValueError:
        pass
    return {"root": str(root),
            "technologies": [{"name": k, "evidence": v} for k, v in found.items()],
            "stack_notes": sorted({str(STACKS / (n + ".md")) for n in stack_names(found)}),
            "project": {"claude_md": (root / "CLAUDE.md").is_file(), "skills": skills, "rules": rules,
                        "mcp_servers_project_scope": mcp}}


def stack_names(found):
    """Map detected technologies to stack-note names."""
    m = {"php-laravel": "php-laravel", "wordpress": "wordpress", "woocommerce": "wordpress", "react": "react",
         "vue": "vue-inertia", "inertia": "vue-inertia", "django": "django", "node": "node", "sql": "sql",
         "docker": "docker", "nginx": "nginx", "linux-server": "linux-server", "ci-cd": "ci-cd"}
    return {m[n] for n in found if n in m}


def cmd_detect(root):
    print(json.dumps(detect(root), indent=2))
    return 0


# ---------- routing ----------

def score(text, triggers):
    text = " " + re.sub(r"\s+", " ", text.lower()) + " "
    hits = []
    for t in triggers:
        if re.search(r"(?<![a-z0-9])" + re.escape(t) + r"(?:s|es)?(?![a-z0-9])", text):
            hits.append(t)
    return hits


def suggest(text, max_n=2, root=".", use_detect=True):
    max_n = max(1, min(int(max_n), MAX_COMBINED))
    scored = []
    for w in playbooks():
        hits = score(text, w["triggers"])
        if hits:
            scored.append((len(hits), w, hits))
    # A playbook for a tool the user named (explicit: true, e.g. Penpot) is kept whenever it matched; the others need
    # at least half the best score, so a weak second match does not pull in another playbook.
    scored.sort(key=lambda x: (not x[1]["explicit"], -x[0], x[1]["name"]))
    chosen = []
    if scored:
        best = max(n for n, w, _ in scored if not w["explicit"]) if any(not w["explicit"] for _, w, _ in scored) else 0
        floor = max(1, math.ceil(best / 2.0))
        chosen = [(w, hits) for n, w, hits in scored if w["explicit"] or n >= floor][:max_n]
    det = detect(root) if use_detect else {"technologies": [], "project": {}}
    have = stack_names({t["name"]: 1 for t in det["technologies"]})
    notes = sorted({n for w, _ in chosen for n in w["stacks"] if n in have})
    return {"workflows": [{"name": w["name"], "min_mode": w["min_mode"], "variants": w["variants"],
                           "matched": hits, "path": w["path"]} for w, hits in chosen],
            "stack_notes": [str(STACKS / (n + ".md")) for n in notes],
            "project": det.get("project", {})}


def cmd_suggest(text, max_n, root, use_detect):
    r = suggest(text, max_n, root, use_detect)
    if not r["workflows"]:
        print("NO WORKFLOW: a plain task; load no playbook.")
        return 0
    print("READ ONLY THESE FILES (playbooks, then stack notes):")
    for w in r["workflows"]:
        extra = (" variants: " + ", ".join(w["variants"])) if w["variants"] else ""
        print("  workflow %-12s min_mode %-8s %s  (matched: %s)%s"
              % (w["name"], w["min_mode"], w["path"], ", ".join(w["matched"]), extra))
    for n in r["stack_notes"]:
        print("  stack    " + n)
    p = r["project"]
    if p.get("skills") or p.get("rules"):
        print("PROJECT FIRST: project skills %s; rules %s. Use one that covers this domain before the core playbook."
              % (", ".join(p.get("skills") or []) or "-", ", ".join(p.get("rules") or []) or "-"))
    return 0


# ---------- design checks ----------

def parse_colour(s):
    s = s.strip().lower()
    m = re.fullmatch(r"#([0-9a-f]{3}|[0-9a-f]{6})", s)
    if m:
        h = m.group(1)
        if len(h) == 3:
            h = "".join(c * 2 for c in h)
        return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
    m = re.fullmatch(r"rgba?\(\s*(\d{1,3})\s*[, ]\s*(\d{1,3})\s*[, ]\s*(\d{1,3})\s*(?:[,/]\s*[\d.]+%?\s*)?\)", s)
    if m and all(0 <= int(x) <= 255 for x in m.groups()):
        return tuple(int(x) for x in m.groups())
    raise ValueError("not a colour: %r (use #rgb, #rrggbb or rgb(r, g, b))" % s)


def luminance(rgb):
    def channel(c):
        c = c / 255.0
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (channel(c) for c in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast_ratio(fg, bg):
    a, b = sorted((luminance(parse_colour(fg)), luminance(parse_colour(bg))), reverse=True)
    return (a + 0.05) / (b + 0.05)


def cmd_contrast(fg, bg, minimum):
    try:
        r = contrast_ratio(fg, bg)
    except ValueError as e:
        return fail(str(e))
    shown = math.floor(r * 100) / 100.0  # never round up across a threshold
    print("contrast %s on %s: %.2f:1 | AA normal text (4.5): %s | AA large text and UI (3.0): %s | AAA (7.0): %s"
          % (fg, bg, shown, "pass" if r >= 4.5 else "FAIL", "pass" if r >= 3.0 else "FAIL",
             "pass" if r >= 7.0 else "FAIL"))
    if minimum is not None and r < minimum:
        print("BELOW MINIMUM %.2f" % minimum)
        return 1
    return 0


def norm_name(name):
    name = name.strip().lower().lstrip("$").lstrip("-")
    return re.sub(r"[.\s_/]+", "-", name).strip("-")


def norm_value(value):
    v = re.sub(r"\s+", " ", str(value).strip().lower()).rstrip(";").strip()
    m = re.fullmatch(r"#([0-9a-f]{3})", v)
    if m:
        v = "#" + "".join(c * 2 for c in m.group(1))
    return v


def flatten_json(node, prefix, out):
    if isinstance(node, dict):
        for leaf in ("$value", "value"):
            if leaf in node and not isinstance(node[leaf], (dict, list)):
                out[norm_name(prefix)] = norm_value(node[leaf])
                return
        for k, v in node.items():
            if str(k).startswith("$"):
                continue
            flatten_json(v, (prefix + "." + str(k)) if prefix else str(k), out)
    elif not isinstance(node, list) and prefix:
        out[norm_name(prefix)] = norm_value(node)


def tokens(path):
    p = Path(path)
    text = read_small(p)
    if not text:
        raise ValueError("cannot read %s" % path)
    out = {}
    if p.suffix.lower() == ".json":
        data = json.loads(text)
        if isinstance(data, dict) and ("$metadata" in data or "$themes" in data):
            for k, v in data.items():  # token sets (Penpot / Tokens Studio export): set names are not part of names
                if not str(k).startswith("$"):
                    flatten_json(v, "", out)
        else:
            flatten_json(data, "", out)
    else:
        text = re.sub(r"(?s)/\*.*?\*/", "", text)
        for m in re.finditer(r"(?m)(--[A-Za-z0-9_-]+|[$@][A-Za-z0-9_-]+)\s*:\s*([^;{}]+);", text):
            out[norm_name(m.group(1))] = norm_value(m.group(2))
    return out


def cmd_tokens(path):
    try:
        t = tokens(path)
    except ValueError as e:
        return fail(str(e))
    for k in sorted(t):
        print("%s = %s" % (k, t[k]))
    print("(%d tokens)" % len(t))
    return 0


def cmd_tokens_diff(a, b, only):
    try:
        ta, tb = tokens(a), tokens(b)
    except ValueError as e:
        return fail(str(e))
    names = {norm_name(n) for n in only} if only else set(ta) | set(tb)
    missing_b = sorted(n for n in names if n in ta and n not in tb)
    missing_a = sorted(n for n in names if n in tb and n not in ta)
    neither = sorted(n for n in names if n not in ta and n not in tb)
    changed = sorted(n for n in names if n in ta and n in tb and ta[n] != tb[n])
    for n in missing_b:
        print("ONLY IN A  %s = %s" % (n, ta[n]))
    for n in missing_a:
        print("ONLY IN B  %s = %s" % (n, tb[n]))
    for n in neither:
        print("IN NEITHER %s" % n)
    for n in changed:
        print("DIFFERENT  %s: %s | %s" % (n, ta[n], tb[n]))
    total = len(missing_a) + len(missing_b) + len(neither) + len(changed)
    print("%s: %d compared, %d difference(s)" % ("NO DIFFERENCE" if not total else "DIFFERENCES", len(names), total))
    return 1 if total else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list")
    d = sub.add_parser("detect")
    d.add_argument("--root", default=".")
    s = sub.add_parser("suggest")
    s.add_argument("--text", required=True)
    s.add_argument("--max", type=int, default=2)
    s.add_argument("--root", default=".")
    s.add_argument("--no-detect", action="store_true")
    c = sub.add_parser("contrast")
    c.add_argument("fg")
    c.add_argument("bg")
    c.add_argument("--min", type=float)
    t = sub.add_parser("tokens")
    t.add_argument("file")
    td = sub.add_parser("tokens-diff")
    td.add_argument("a")
    td.add_argument("b")
    td.add_argument("--only", nargs="+")
    a = ap.parse_args(argv)
    if a.cmd == "list":
        return cmd_list()
    if a.cmd == "detect":
        return cmd_detect(a.root)
    if a.cmd == "suggest":
        return cmd_suggest(a.text, a.max, a.root, not a.no_detect)
    if a.cmd == "contrast":
        return cmd_contrast(a.fg, a.bg, a.min)
    if a.cmd == "tokens":
        return cmd_tokens(a.file)
    return cmd_tokens_diff(a.a, a.b, a.only)


if __name__ == "__main__":
    sys.exit(main())
