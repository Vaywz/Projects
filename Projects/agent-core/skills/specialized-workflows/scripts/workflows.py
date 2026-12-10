#!/usr/bin/env python3
"""Workflow routing and read-only design checks for AgentCore's specialized workflows.

Writes nothing, anywhere. Reads only the plugin's playbooks, a fixed list of configuration files in the project's
component folders, and the files a check names. Component folders (an application in backend/, apps/web/, ...) are
found by a bounded, breadth-first discovery of folder listings: limited depth, folder and entry counts; dependency,
build, cache and hidden folders, folders ignored by .gitignore, folders the project's Claude Code settings deny to
Read, and folders excluded (--exclude, or kept for the project in the AgentCore runtime) are never entered. A bare Read
deny stops every read of project content. Never an unrestricted walk of the repository.

    python3 -I -B <skill dir>/scripts/workflows.py COMMAND ...

  list                              the playbooks: name, minimum mode, summary
  detect [--root DIR] [--max-depth N] [--max-dirs N] [--max-entries N] [--max-components N] [--exclude GLOB ...]
                                    technologies and component folders from known configuration files, the project's
                                    own skills and rules, and MCP server names configured at project scope (names
                                    only, never values)
  suggest --text TEXT [--max N] [--root DIR] [--no-detect | --techs A,B]
                                    the playbooks a task needs (at most N, default 2, never more than 3) and the stack
                                    notes of detected technologies those playbooks use; nothing for a plain task.
                                    --techs reuses a stack already detected (no discovery walk); --no-detect routes
                                    without stack notes
  contrast FG BG [--min RATIO]      WCAG contrast ratio of two colours (#rgb, #rrggbb, rgb()); exit 1 below --min
  tokens FILE                       design tokens in a CSS/SCSS/LESS or JSON file, normalised, one per line
  tokens-diff A B [--only NAME ...] tokens missing on either side or with different values; exit 1 on a difference

Exit codes: 0 done; 1 a check found a difference or a value below the minimum; 2 a usage error.
"""
import argparse
import fnmatch
import json
import math
import os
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


# ---------- bounded component discovery ----------
#
# Applications are often not at the top of the repository (backend/, apps/web/, services/api/). Discovery walks the
# folder tree breadth-first, shallow folders first, within fixed limits, and stops at the first limit reached: never an
# unrestricted recursive scan. It reads folder listings only; a component is a folder holding a dependency manifest or
# a framework entry point. Dependency, build, cache and hidden folders are never entered, nor folders the project's
# Claude Code settings deny to Read, nor folders the user excluded.

MARKERS = {"composer.json", "package.json", "pyproject.toml", "requirements.txt", "setup.py", "manage.py", "artisan",
           "wp-config.php"}
EXCLUDED_DIRS = {"node_modules", "vendor", "bower_components", "jspm_packages", "__pycache__", "site-packages",
                 "dist", "build", "out", "target", "coverage", "storage", "cache", "caches", "tmp", "temp", "logs"}
DISCOVERY_DEFAULTS = {"max_depth": 4, "max_dirs": 500, "max_entries": 20000, "max_components": 20}
DISCOVERY_CEILINGS = {"max_depth": 8, "max_dirs": 5000, "max_entries": 200000, "max_components": 50}


def discovery_limits(given=None):
    limits = dict(DISCOVERY_DEFAULTS)
    for k, v in (given or {}).items():
        if k in limits and isinstance(v, int) and not isinstance(v, bool):
            limits[k] = v
    return {k: max(0 if k == "max_depth" else 1, min(v, DISCOVERY_CEILINGS[k])) for k, v in limits.items()}


# Windows and macOS file systems are case-insensitive by default: a rule for Secrets/ must also hide secrets/.
FOLD_CASE = os.name == "nt" or sys.platform == "darwin"
_REPARSE_MOUNT_POINT = 0xA0000003  # a Windows directory junction (stat.IO_REPARSE_TAG_MOUNT_POINT)


def is_link(entry):
    """A directory entry that leads elsewhere: a symbolic link or a Windows junction. Walks never follow one."""
    try:
        if entry.is_symlink():
            return True
        return os.name == "nt" and getattr(entry.stat(follow_symlinks=False), "st_reparse_tag", 0) == _REPARSE_MOUNT_POINT
    except OSError:
        return True


def norm_rel(rel):
    """The canonical spelling of a project-relative path: forward slashes, no empty or '.' parts and, on Windows,
    no trailing dots or spaces (which Windows drops when it opens the file). None for a path that climbs ('..')."""
    parts = []
    for part in str(rel or "").replace("\\", "/").split("/"):
        if os.name == "nt":
            part = part.rstrip(" .") if part not in (".", "..") else part
        if part in ("", "."):
            continue
        if part == "..":
            return None
        parts.append(part)
    return "/".join(parts)


def _fold(text):
    return text.casefold() if FOLD_CASE else text


def path_matches(rel, pattern):
    """Whether a project-relative path (posix) falls under a gitignore-style pattern ('dir/**', '**/x', 'a/*.json').
    Case-insensitive on Windows and macOS, like their file systems."""
    rel = _fold(rel)
    p = _fold((pattern or "").strip())
    if p.startswith("./"):
        p = p[2:]
    elif p.startswith("/") and not p.startswith("//"):
        p = p[1:]  # in a project's settings, /path is relative to the project
    if not p or p.startswith(("//", "~")):
        return False
    variants = {p, p[3:]} if p.startswith("**/") else {p}
    for v in variants:
        if not v:
            continue
        base = v[:-3] if v.endswith("/**") else v.rstrip("/")
        if fnmatch.fnmatchcase(rel, v) or fnmatch.fnmatchcase(rel, base):
            return True
        if base and (rel.startswith(base + "/") if not any(c in base for c in "*?[")
                     else any(fnmatch.fnmatchcase("/".join(rel.split("/")[:n]), base)
                              for n in range(1, rel.count("/") + 1))):
            return True
    return False


def read_denies(root):
    """Read() deny rules of the project's Claude Code settings: ([project-relative patterns], all reads denied).
    The settings files are the only files read to decide this; a rule for a path outside the project is ignored."""
    pats, everything = [], False
    top = root.as_posix().rstrip("/")
    forms = [top]
    if re.match(r"^[A-Za-z]:/", top):
        forms.append("/" + top[0].lower() + top[2:])  # //c/Users/... form of C:/Users/...
    for name in ("settings.json", "settings.local.json"):
        try:
            data = json.loads(read_small(root / ".claude" / name) or "{}")
            deny = (data.get("permissions") or {}).get("deny") or []
        except (ValueError, AttributeError):
            continue
        for rule in deny if isinstance(deny, list) else []:
            rule = str(rule).strip()
            m = re.fullmatch(r"Read(?:\((.*)\))?", rule)
            if not m:
                continue
            pat = (m.group(1) or "").strip()
            if pat in ("", "*", "**", "./**", "/**", "./*"):
                everything = True
                continue
            if pat.startswith("//"):  # an absolute path: kept only when it is inside this project
                absolute = pat[1:]
                for form in forms:
                    a, f = (absolute.casefold(), form.casefold()) if os.name == "nt" else (absolute, form)
                    if a == f or a == f + "/**":
                        everything = True
                    elif a.startswith(f + "/"):
                        pats.append(absolute[len(form) + 1:])
                continue
            pats.append(pat)
    return pats, everything


class Access:
    """What the scripts may read in a project, enforced by the scripts themselves (Claude Code's permission rules do
    not reach a Python process): Read() deny rules of the project's settings (a bare Read denies everything) and the
    user's exclusions. Every listing, read, hash and retrieval asks it first."""

    def __init__(self, root, exclude=()):
        self.root = Path(root).resolve()
        denies, self.everything = read_denies(self.root)
        self.rules = [("excluded by the user", x) for x in exclude or ()] + \
                     [("denied by a Read rule", x) for x in denies]

    def why(self, rel):
        """Why the path, as written, may not be read (None: it may). The spelling is normalised first ('./a',
        'a/./b', Windows trailing dots and letter case), so another spelling of a hidden path is hidden too."""
        if self.everything:
            return "denied by a Read rule"
        rel = norm_rel(rel)
        if rel is None:
            return "not a path inside the project"
        if not rel:
            return None
        for why, pattern in self.rules:
            if path_matches(rel, pattern):
                return why
        return None

    def why_file(self, rel):
        """why(), and also for where the path really leads: a symbolic link or junction (anywhere along it) that
        leaves the project or reaches a hidden path is refused. For a path named explicitly before it is read; the
        target is resolved through the file system's metadata only, never by reading the file."""
        why = self.why(rel)
        if why:
            return why
        rel = norm_rel(rel)
        p = self.root / rel if rel else self.root
        if not os.path.lexists(str(p)):
            return None
        real = Path(os.path.realpath(str(p)))
        if real != self.root and self.root not in real.parents:
            return "leads outside the project through a link"
        real_rel = real.relative_to(self.root).as_posix() if real != self.root else ""
        if _fold(real_rel) != _fold(rel):
            inner = self.why(real_rel)
            if inner:
                return inner + " (reached through a link)"
        return None

    def allows(self, rel):
        return self.why(rel) is None


# .gitignore rules for discovery (a subset of git's syntax: comments, negation, anchoring, folder-only patterns,
# *, ?, ** and character classes). Read only from the folders discovery lists anyway, and .git/info/exclude.

GITIGNORE_BYTES, GITIGNORE_LINES = 64 * 1024, 1000


def glob_regex(pattern):
    out, i = [], 0
    while i < len(pattern):
        c = pattern[i]
        if pattern.startswith("**/", i):
            out.append("(?:.*/)?")
            i += 3
        elif pattern.startswith("/**", i) and i + 3 == len(pattern):
            out.append("(?:/.*)?")
            i += 3
        elif pattern.startswith("**", i):
            out.append(".*")
            i += 2
        elif c == "*":
            out.append("[^/]*")
            i += 1
        elif c == "?":
            out.append("[^/]")
            i += 1
        elif c == "[":
            j = pattern.find("]", i + 1)
            if j < 0:
                out.append(re.escape(c))
                i += 1
            else:
                body = pattern[i + 1:j].replace("\\", "\\\\")
                out.append("[" + ("^" + body[1:] if body.startswith("!") else body) + "]")
                i = j + 1
        else:
            out.append(re.escape(c))
            i += 1
    return re.compile("".join(out) + r"\Z")


def gitignore_rules(text, base):
    rules = []
    for line in text.splitlines()[:GITIGNORE_LINES]:
        line = line.rstrip()
        if not line or line.startswith("#"):
            continue
        neg = line.startswith("!")
        if neg:
            line = line[1:]
        if line.startswith("\\"):
            line = line[1:]
        dir_only = line.endswith("/")
        line = line.rstrip("/")
        if not line:
            continue
        anchored = "/" in line
        try:
            rules.append((base, anchored, dir_only, neg, glob_regex(line.lstrip("/"))))
        except re.error:
            continue
    return rules


def git_ignored(rel, is_dir, rules):
    ignored = False
    for base, anchored, dir_only, neg, rx in rules:
        if base and not rel.startswith(base + "/"):
            continue
        if dir_only and not is_dir:
            continue
        sub = rel[len(base) + 1:] if base else rel
        if rx.match(sub if anchored else sub.rsplit("/", 1)[-1]):
            ignored = not neg
    return ignored


def discover(root, limits=None, exclude=(), gitignore=True, access=None):
    """Component folders under root, breadth-first and bounded. Reads folder listings only (and .gitignore files of
    listed folders). Nothing at all when the project's settings deny Read."""
    root = Path(root).resolve()
    lim = discovery_limits(limits)
    access = access or Access(root, exclude)
    out = {"limits": lim, "dirs": 0, "entries": 0, "deeper": 0, "truncated": [], "skipped": [], "components": [],
           "restricted": access.everything, "gitignore": bool(gitignore)}
    if access.everything:
        out["truncated"].append("the project's settings deny Read: nothing in the project is read")
        return out

    def skip(text):
        if len(out["skipped"]) < 20:
            out["skipped"].append(text)

    base_rules = []
    if gitignore and access.allows(".git/info/exclude") and (root / ".git" / "info" / "exclude").is_file():
        base_rules = gitignore_rules(read_small(root / ".git" / "info" / "exclude")[:GITIGNORE_BYTES], "")
    queue = [(root, "", 0, base_rules)]
    while queue:
        folder, rel, depth, rules = queue.pop(0)
        if out["dirs"] >= lim["max_dirs"]:
            out["truncated"].append("folder limit %d reached" % lim["max_dirs"])
            break
        out["dirs"] += 1
        try:
            entries = sorted(os.scandir(folder), key=lambda e: e.name)
        except OSError:
            continue
        if out["entries"] + len(entries) > lim["max_entries"]:
            out["truncated"].append("entry limit %d reached" % lim["max_entries"])
            break
        out["entries"] += len(entries)
        names = {e.name.lower() for e in entries}
        if "pyvenv.cfg" in names:
            continue  # a Python virtual environment
        if gitignore and ".gitignore" in names:
            grel = (rel + "/" if rel else "") + ".gitignore"
            if access.allows(grel):
                rules = rules + gitignore_rules(read_small(folder / ".gitignore")[:GITIGNORE_BYTES], rel)
        markers = []
        for e in entries:
            try:
                if not e.is_file(follow_symlinks=False):
                    continue
            except OSError:
                continue
            frel = (rel + "/" if rel else "") + e.name
            if e.name.lower() not in MARKERS:
                continue
            why = access.why(frel) or ("ignored by .gitignore" if git_ignored(frel, False, rules) else None)
            if why:
                skip("%s (%s)" % (frel, why))
                continue
            markers.append(frel)
        if markers or not rel:
            if markers and len(out["components"]) >= lim["max_components"]:
                if "component limit" not in " ".join(out["truncated"]):
                    out["truncated"].append("component limit %d reached" % lim["max_components"])
            else:
                out["components"].append({"path": rel or ".", "markers": markers})
        for e in entries:
            try:
                if not e.is_dir(follow_symlinks=False) or is_link(e):
                    continue  # symbolic links and Windows junctions are never followed
            except OSError:
                continue
            if e.name.startswith(".") or e.name.lower() in EXCLUDED_DIRS:
                continue
            drel = (rel + "/" if rel else "") + e.name
            why = access.why(drel) or ("ignored by .gitignore" if git_ignored(drel, True, rules) else None)
            if why:
                skip("%s/ (%s)" % (drel, why))
                continue
            if depth >= lim["max_depth"]:
                out["deeper"] += 1  # expected in any real project: reported, not an error
                continue
            queue.append((Path(e.path), drel, depth + 1, rules))
    root_comp = [c for c in out["components"] if c["path"] == "."]
    if root_comp and not root_comp[0]["markers"]:
        root_comp[0]["repository_only"] = True  # the top of the repository, for repository-wide files (CI, compose)
    return out


def persisted_settings(root):
    """The discovery settings kept in the AgentCore runtime for this project (limits, exclusions, .gitignore
    switch); empty when the runtime is not available. Reads the runtime's config files only."""
    try:
        sys.path.insert(0, str(SKILL.parents[1] / "lib"))
        import agentcore_runtime as rt
        return rt.discovery_settings(cwd=root)
    except Exception:  # noqa: BLE001 - the runtime is optional for routing
        return {"limits": {}, "exclude": [], "gitignore": True}
    finally:
        sys.path.pop(0)


def detect_in(base, prefix, denied=lambda rel: False):
    """Technologies from the known configuration files of one folder; evidence is relative to the project."""
    found = {}

    def add(name, evidence):
        found.setdefault(name, evidence)

    def ev(rel):
        return (prefix + "/" + rel) if prefix else rel

    def exists(rel):
        return not denied(ev(rel)) and (base / rel).exists()

    def read(rel):
        return "" if denied(ev(rel)) else read_small(base / rel)

    composer = read("composer.json")
    ckeys = json_keys(composer, "require", "require-dev")
    package = read("package.json")
    pkeys = json_keys(package, "dependencies", "devDependencies", "peerDependencies")
    if composer:
        add("php", ev("composer.json"))
    if exists("artisan") or "laravel/framework" in ckeys:
        add("php-laravel", ev("artisan") if exists("artisan") else ev("composer.json") + ": laravel/framework")
    if "filament/filament" in ckeys:
        add("filament", ev("composer.json") + ": filament/filament")
    if "livewire/livewire" in ckeys:
        add("livewire", ev("composer.json") + ": livewire/livewire")
    # evidence is "<project-relative path>" or "<path>: <detail>", so the read policy can hide it later
    wp = next((f for f in ("wp-config.php", "wp-content") if exists(f)), None)
    if wp or {"johnpbloch/wordpress", "roots/wordpress"} & ckeys:
        add("wordpress", ev(wp) if wp else ev("composer.json") + ": wordpress")
    if exists("wp-content/plugins/woocommerce"):
        add("woocommerce", ev("wp-content/plugins/woocommerce"))
    elif any("woocommerce" in k for k in ckeys):
        add("woocommerce", ev("composer.json") + ": woocommerce")
    if pkeys & {"react", "next", "@remix-run/react"}:
        add("react", ev("package.json") + ": react")
    if "vue" in pkeys or "nuxt" in pkeys:
        add("vue", ev("package.json") + ": vue")
    if any(k.startswith("@inertiajs/") for k in pkeys):
        add("inertia", ev("package.json") + ": inertia")
    elif "inertiajs/inertia-laravel" in ckeys:
        add("inertia", ev("composer.json") + ": inertia")
    if package:
        add("node", ev("package.json"))
    if "vite" in pkeys:
        add("vite", ev("package.json") + ": vite")
    if "typescript" in pkeys:
        add("typescript", ev("package.json") + ": typescript")
    if "tailwindcss" in pkeys:
        add("tailwind", ev("package.json") + ": tailwindcss")
    pwconf = next((f for f in ("playwright.config.ts", "playwright.config.js") if exists(f)), None)
    if "@playwright/test" in pkeys or "playwright" in pkeys or pwconf:
        add("playwright", ev(pwconf) if pwconf else ev("package.json") + ": playwright")
    pyfiles = {n: read(n) for n in ("pyproject.toml", "requirements.txt", "requirements-dev.txt")}
    py = "\n".join(pyfiles.values())
    pyfirst = next((n for n, t in pyfiles.items() if t.strip()), None)
    if pyfirst or exists("setup.py"):
        add("python", ev(pyfirst or "setup.py"))
    djfile = next((n for n, t in pyfiles.items() if re.search(r"(?im)^\s*[\"']?django\b", t)), None)
    if exists("manage.py") or djfile:
        add("django", ev("manage.py") if exists("manage.py") else ev(djfile) + ": django")
    compose_names = ("docker-compose.yml", "docker-compose.yaml", "compose.yml", "compose.yaml")
    composes = {n: read(n) for n in compose_names}
    compose = "\n".join(composes.values())
    cfirst = next((n for n, t in composes.items() if t.strip()), None)
    if exists("Dockerfile") or cfirst:
        add("docker", ev("Dockerfile" if exists("Dockerfile") else cfirst))
    for d in ("nginx.conf", "nginx", "docker/nginx", ".docker/nginx", "deploy/nginx"):
        if exists(d):
            add("nginx", ev(d))
            break
    for d in (".github/workflows", ".gitlab-ci.yml", "bitbucket-pipelines.yml", "Jenkinsfile", ".circleci",
              "azure-pipelines.yml"):
        if exists(d):
            add("ci-cd", ev(d))
            break
    for d in ("database/migrations", "migrations", "alembic.ini", "prisma/schema.prisma", "schema.sql"):
        if exists(d):
            add("sql", ev(d))
            break
    dbfile = next((n for n, t in composes.items() if re.search(r"(?i)\b(mysql|mariadb|postgres|postgresql)\b", t)),
                  None)
    if "sql" not in found and dbfile:
        add("sql", ev(dbfile) + ": database service")
    units = []  # systemd unit files, by name only, in folders and files the read policy allows
    for folder in ("", "deploy"):
        if (folder and denied(ev(folder))) or not (base / folder).is_dir():
            continue
        for p in sorted((base / folder).glob("*.service")):
            unit = (folder + "/" if folder else "") + p.name
            if not denied(ev(unit)):
                units.append(unit)
    for d in ("ansible.cfg", "deploy", "Procfile", "Vagrantfile"):
        if exists(d):
            add("linux-server", ev(d))
            break
    if "linux-server" not in found and units:
        add("linux-server", ev(units[0]))
    return found


def project_info(root, access):
    """The project's own skills and rules (names) and MCP server names at project scope; nothing when denied."""
    claude = root / ".claude"
    skills = sorted(p.parent.name for p in (claude / "skills").glob("*/SKILL.md")
                    if access.allows(p.relative_to(root).as_posix())) if access.allows(".claude/skills") else []
    rules = sorted(p.name for p in (claude / "rules").glob("*.md")
                   if access.allows(p.relative_to(root).as_posix())) if access.allows(".claude/rules") else []
    mcp = []
    if access.allows(".mcp.json"):
        try:
            data = json.loads(read_small(root / ".mcp.json") or "{}")
            servers = data.get("mcpServers") if isinstance(data, dict) else None
            mcp = sorted(servers) if isinstance(servers, dict) else []
        except ValueError:
            pass
    return {"claude_md": access.allows("CLAUDE.md") and (root / "CLAUDE.md").is_file(), "skills": skills,
            "rules": rules, "mcp_servers_project_scope": mcp, "read_denied": access.everything}


def detect(root, limits=None, exclude=(), discovered=None, access=None, gitignore=True):
    """Technologies of the project and of each component folder that bounded discovery finds, within Access."""
    root = Path(root).resolve()
    access = access or Access(root, exclude)
    disc = discovered or discover(root, limits, exclude, gitignore, access)
    found, components = {}, []
    for comp in [] if access.everything else disc["components"]:
        rel = comp["path"]
        techs = detect_in(root if rel == "." else root / rel, "" if rel == "." else rel,
                          lambda r: access.why_file(r) is not None)
        for name, evidence in techs.items():
            found.setdefault(name, evidence)
        if comp["markers"]:
            components.append({"path": rel, "manifests": comp["markers"],
                               "technologies": [{"name": k, "evidence": v} for k, v in techs.items()]})
    return {"root": str(root),
            "technologies": [{"name": k, "evidence": v} for k, v in found.items()],
            "components": components,
            "discovery": {k: disc.get(k) for k in ("limits", "dirs", "entries", "deeper", "truncated", "skipped",
                                                    "restricted", "gitignore")},
            "stack_notes": sorted({str(STACKS / (n + ".md")) for n in stack_names(found)}),
            "project": project_info(root, access)}


def detect_with_settings(root, limits=None, exclude=()):
    """detect() with the settings kept in the runtime for this project, plus those given on the command line."""
    cfg = persisted_settings(root)
    merged = dict(cfg["limits"], **(limits or {}))
    return detect(root, merged, list(cfg["exclude"]) + [x for x in exclude or () if x not in cfg["exclude"]],
                  gitignore=cfg["gitignore"])


def stack_names(found):
    """Map detected technologies to stack-note names."""
    m = {"php-laravel": "php-laravel", "wordpress": "wordpress", "woocommerce": "wordpress", "react": "react",
         "vue": "vue-inertia", "inertia": "vue-inertia", "django": "django", "node": "node", "sql": "sql",
         "docker": "docker", "nginx": "nginx", "linux-server": "linux-server", "ci-cd": "ci-cd",
         "filament": "php-laravel", "livewire": "php-laravel"}
    return {m[n] for n in found if n in m}


def cmd_detect(root, limits, exclude):
    print(json.dumps(detect_with_settings(root, limits, exclude), indent=2))
    return 0


# ---------- routing ----------

def score(text, triggers):
    text = " " + re.sub(r"\s+", " ", text.lower()) + " "
    hits = []
    for t in triggers:
        if re.search(r"(?<![a-z0-9])" + re.escape(t) + r"(?:s|es)?(?![a-z0-9])", text):
            hits.append(t)
    return hits


# Playbooks that bring governance context (infrastructure, client delivery): as the best match one trigger is
# enough, but as an extra playbook beside another domain they need two, so a word like "deploy" in ordinary
# development ("the deploy date formatter") does not load infrastructure or delivery context.
HEAVY = {"devops", "crypto-readiness", "product-delivery"}


def suggest(text, max_n=2, root=".", use_detect=True, techs=None):
    max_n = max(1, min(int(max_n), MAX_COMBINED))
    scored = []
    for w in playbooks():
        hits = score(text, w["triggers"])
        if hits:
            scored.append((len(hits), w, hits))
    # A playbook for a tool the user named (explicit: true, e.g. Penpot) is kept whenever it matched; the others need
    # at least half the best score, so a weak second match does not pull in another playbook.
    scored.sort(key=lambda x: (not x[1]["explicit"], -x[0], x[1]["name"] in HEAVY, x[1]["name"]))
    chosen = []
    if scored:
        best = max(n for n, w, _ in scored if not w["explicit"]) if any(not w["explicit"] for _, w, _ in scored) else 0
        floor = max(1, math.ceil(best / 2.0))
        chosen = [(w, hits) for n, w, hits in scored if w["explicit"] or n >= floor][:max_n]
        chosen = [(w, hits) for i, (w, hits) in enumerate(chosen)
                  if i == 0 or w["name"] not in HEAVY or len(hits) >= 2]
    if techs is not None:  # the stack is already known (K init or an earlier detect): no discovery walk
        root_path = Path(root).resolve()
        det = {"technologies": [{"name": t} for t in techs],
               "project": project_info(root_path, Access(root_path, persisted_settings(root_path)["exclude"]))}
    elif use_detect:
        det = detect_with_settings(root)
    else:
        det = {"technologies": [], "project": {}}
    have = stack_names({t["name"]: 1 for t in det["technologies"]})
    notes = sorted({n for w, _ in chosen for n in w["stacks"] if n in have})
    return {"workflows": [{"name": w["name"], "min_mode": w["min_mode"], "variants": w["variants"],
                           "matched": hits, "path": w["path"]} for w, hits in chosen],
            "stack_notes": [str(STACKS / (n + ".md")) for n in notes],
            "project": det.get("project", {})}


def cmd_suggest(text, max_n, root, use_detect, techs=None):
    r = suggest(text, max_n, root, use_detect, techs)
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
    for k in DISCOVERY_DEFAULTS:
        d.add_argument("--" + k.replace("_", "-"), type=int, dest=k)
    d.add_argument("--exclude", action="append", default=[])
    s = sub.add_parser("suggest")
    s.add_argument("--text", required=True)
    s.add_argument("--max", type=int, default=2)
    s.add_argument("--root", default=".")
    s.add_argument("--no-detect", action="store_true")
    s.add_argument("--techs", help="the detected technologies, comma-separated (from K init or detect): routes "
                                   "with their stack notes without walking the project again")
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
        return cmd_detect(a.root, {k: getattr(a, k) for k in DISCOVERY_DEFAULTS if getattr(a, k) is not None},
                          a.exclude)
    if a.cmd == "suggest":
        techs = [t.strip() for t in a.techs.split(",") if t.strip()] if a.techs is not None else None
        return cmd_suggest(a.text, a.max, a.root, not a.no_detect, techs)
    if a.cmd == "contrast":
        return cmd_contrast(a.fg, a.bg, a.min)
    if a.cmd == "tokens":
        return cmd_tokens(a.file)
    return cmd_tokens_diff(a.a, a.b, a.only)


if __name__ == "__main__":
    sys.exit(main())
