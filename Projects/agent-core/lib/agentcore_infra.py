#!/usr/bin/env python3
"""Infrastructure governance for AgentCore: an infrastructure registry per project, explicitly registered context
sources, environment classification, a deny-by-default catalogue of typed operations, a deterministic Sentinel, the
user's approval bound to the exact operation and state, a hash-chained operation journal, provided observations,
infrastructure drift and a crypto-readiness inventory.

Governance, planning, validation, approval, audit and dry runs only. This script never connects to a server, opens
a network connection, runs a shell, reads a credential or scans anything. Remote execution does not exist in this
release: every remote operation is simulated (nothing runs) or handed over to the user after their approval. The one
operation it executes is `config-metadata` on the local environment: the sha256 and size of a project file, computed
in-process, under the project's read policy. Approvals, Observer CLEAR and Judge APPROVED never replace each other.

    python3 -I -B <plugin>/lib/agentcore_infra.py COMMAND ...      (run from the project)

  where | status [--json]                     folders used | registry, operations and journal at a glance
  init --client ID --project ID [--company ID] --user Q
                                              the registry's client and project identity (set once, never moved)
  record add (--file F | --stdin) [--user Q]  add or replace records (JSON, or ```agentcore-record``` blocks)
  record list [--environment E] | record show REC | record verify REC --user Q [--evidence E]
  context register --layer company|client|project|component|environment --path P --scope S --provenance T
                   [--user Q] [--verified-by E]      an explicitly authorised context source (a file)
  context list [--component C] [--environment E]     the sources that apply, in precedence order
  capabilities | playbook [NAME]              the typed operations | the infrastructure playbooks
  brief REC [--ledger L --task ID]            bounded facts for the DevOps agent (written to the session)
  propose (--file F | --stdin) [--ledger L --task ID]   an operation from a ```agentcore-op``` block or JSON
  show OP | check OP [--json]                 an operation | the Sentinel's deterministic validation
  review OP | approve OP --go TEXT --sha PREFIX       the complete review | the user's go on exactly that review
  simulate OP | run OP | handover OP | stop OP --reason R
  report OP --by user|agent --status succeeded|failed|unknown --text T [--observation OBS]
  observe REC (--file F | --stdin) --source user|fixture|agent [--user Q]
  baseline REC --observation OBS --user Q | drift REC [--json]
  journal verify | journal show [--op OP] [--limit N]
  crypto add (--file F | --stdin) | crypto report [--json]

State (per project, shared by its worktrees, never in the repository):
  <runtime>/projects/<project>/infra/registry.json     header, records, contexts, baselines, crypto inventory
  <runtime>/projects/<project>/infra/journal.jsonl     append-only, hash-chained journal (journal.head: last hash)
  <runtime>/projects/<project>/infra/ops/OP-n.json     each proposed operation, written once (plus OP-n.plan.md)
  <runtime>/projects/<project>/infra/observations/OBS-n.json   provided or computed observations (sanitized)
Exit codes: 0 done or PASS; 1 refused, DENY or a difference found; 2 a usage error. Standard library only.
"""
import argparse
import datetime as dt
import hashlib
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import agentcore_runtime as rt  # noqa: E402  (the plugin's own module, by absolute path; -I keeps the cwd out)
from agentcore_runtime import PlaceError  # noqa: E402

PLAYBOOK_DIR = rt.PLUGIN_ROOT / "skills" / "specialized-workflows" / "references" / "infrastructure"
ENVIRONMENTS = ("local", "development", "testing", "staging", "production", "unknown")
REMOTE = ("development", "testing", "staging", "production", "unknown")
GUARDED = ("staging", "production", "unknown")     # consequential: strict mode, verified identity, current state
LAYERS = ("company", "client", "project", "component", "environment")  # the core's own policies come first
KINDS = ("server", "service", "database", "storage", "network", "dns", "certificate", "backup", "platform", "other")
NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._@:-]{0,127}$")
REC_ID = re.compile(r"^[a-z0-9][a-z0-9-]{1,47}$")
IDENT = re.compile(r"^[a-z0-9][a-z0-9-]{1,47}$")
VERSION = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._+-]{0,63}$")
SHA = re.compile(r"^[0-9a-f]{64}$")
CRED_REF = re.compile(r"^(vault|1password|bitwarden|keepass|aws-sm|aws-ssm|azure-kv|gcp-sm|doppler|sops|ci-secret|"
                      r"env-name|k8s-secret|other):[A-Za-z0-9_./@-]{1,200}$")
REF_LISTS = {"service": "services", "check": "checks", "certificate": "certificates", "backup": "backups",
             "mount": "mounts", "resource": "resources"}

# The typed operation catalogue: deny by default. A record allows only the operations it lists in `capabilities`.
# kind read: observes; kind change: alters state (planned, approved and handed over; never executed here).
# Parameters: name -> (type, required). Types: a REF_LISTS key (must be listed on the record), component (the
# record's own), config (one of the record's config_refs), version, sha256, int:MIN:MAX.
CATALOGUE = {
    "service-status": ("read", {"service": ("service", True)}, "state of one listed service"),
    "deployment-version": ("read", {"component": ("component", True)}, "the deployed version of the component"),
    "health-check": ("read", {"check": ("check", True)}, "the result of one listed health check"),
    "disk-usage": ("read", {"mount": ("mount", False)}, "disk usage of a listed mount"),
    "resource-usage": ("read", {}, "CPU and memory usage summary"),
    "log-excerpt": ("read", {"service": ("service", True), "lines": ("int:1:200", False),
                             "since_minutes": ("int:1:1440", False)}, "a sanitized excerpt of one service's log"),
    "certificate-metadata": ("read", {"certificate": ("certificate", True)}, "public metadata of a listed certificate"),
    "backup-status": ("read", {"backup": ("backup", True)}, "status of a listed backup"),
    "config-metadata": ("read", {"path": ("config", True)}, "sha256 and size of a listed configuration file"),
    "deploy": ("change", {"component": ("component", True), "version": ("version", True)}, "deploy a version"),
    "rollback": ("change", {"component": ("component", True), "version": ("version", True)},
                 "return to a previous version"),
    "restart": ("change", {"service": ("service", True)}, "restart one listed service"),
    "config-apply": ("change", {"path": ("config", True), "sha256": ("sha256", True)},
                     "apply a configuration file of a known sha256"),
    "migrate": ("change", {"component": ("component", True), "migration": ("version", True)},
                "run one named database migration"),
    "restore": ("change", {"backup": ("backup", True)}, "restore a listed backup"),
    "certificate-replace": ("change", {"certificate": ("certificate", True)}, "replace a listed certificate"),
    "delete": ("change", {"resource": ("resource", True)}, "delete a listed resource"),
}
DESTRUCTIVE = {"migrate", "restore", "delete"}
LOCAL_EXECUTOR = {"config-metadata"}   # the only executor: in-process, local environment, project files only
READ_FIELDS = ("target", "environment", "operation", "reason")
CHANGE_FIELDS = READ_FIELDS + ("expected_effect", "affected_services", "risks", "preconditions", "current_state",
                               "desired_state", "steps", "verification", "rollback", "stop_conditions")
OP_FIELDS = set(CHANGE_FIELDS) | {"params", "playbook", "supersedes"}
LIST_FIELDS = ("affected_services", "risks", "preconditions", "steps", "verification", "rollback", "stop_conditions")
RECORD_FIELDS = {"id", "client", "project", "environment", "kind", "component", "name", "provider", "stack",
                 "services", "checks", "certificates", "backups", "mounts", "resources", "depends_on", "config_refs",
                 "deploy_method", "owner", "capabilities", "credential_refs", "playbooks", "env_source", "risks",
                 "decisions", "retired", "notes"}
OBS_FIELDS = {"target", "environment", "observed_at", "deployment_version", "service_status", "service_config_sha256",
              "config_sha256", "certificate", "dependencies", "disk_usage_percent", "resource_usage", "backup",
              "health", "log_excerpt"}
DRIFT_FIELDS = ("environment", "deployment_version", "service_config_sha256", "config_sha256", "dependencies",
                "certificate")
CRYPTO_CATEGORIES = ("tls-certificate", "ssh-auth", "crypto-library", "protocol", "identity", "code-signing",
                     "backup", "data-at-rest", "key-management", "other")
CRYPTO_FIELDS = {"id", "target", "category", "item", "algorithm", "key_size", "protocol", "library", "location",
                 "protects", "owner", "change_method", "data_lifetime", "provider", "advisory_refs", "source",
                 "source_detail", "verified", "migration", "review_by", "notes"}
DEFAULTS = {"max_approval_age_hours": 24, "max_observation_age_hours": 24, "max_verification_age_days": 90,
            "max_ops_per_task": 5, "max_simulations_per_op": 3}
CEILINGS = {"max_approval_age_hours": 168, "max_observation_age_hours": 168, "max_verification_age_days": 365,
            "max_ops_per_task": 20, "max_simulations_per_op": 10}
MAX_TEXT = 2000
MAX_LOG = 4000
SECRET_KEYS = re.compile(r"(?i)^(password|passwd|secret|token|api_?key|private_?key|connection_?string|dsn|"
                         r"client_secret|access_key|secret_key)$")
SECRETS = [
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY"),
    re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"),
    re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}"),
    re.compile(r"\bxox[abpr]-[A-Za-z0-9-]{10,}"),
    re.compile(r"\b(?:sk|rk)-[A-Za-z0-9_-]{20,}"),
    re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}"),
    re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._~+/-]{16,}"),
    re.compile(r"\b[a-z][a-z0-9+.-]{1,20}://[^\s:/@]+:[^\s@/]+@"),
    re.compile(r"(?i)\b(?:password|passwd|pwd|secret|token|api_?key|private_?key)\s*[:=]\s*\S{4,}"),
]
SENSITIVE_PARTS = {".ssh", ".aws", ".kube", ".gnupg", ".docker", ".azure", ".config/gcloud", ".claude", ".password-store"}
SENSITIVE_NAMES = re.compile(r"(?i)(^\.env(\..*)?$|\.pem$|\.key$|\.p12$|\.pfx$|^id_(rsa|ecdsa|ed25519|dsa)|\.tfstate|"
                             r"kubeconfig|credentials|secrets?\.)")
CONTEXT_SUFFIXES = (".md", ".txt", ".json", ".yaml", ".yml")


class Refused(Exception):
    pass


def now():
    return rt.now()


def parse_time(text):
    try:
        t = dt.datetime.fromisoformat(str(text).replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return None
    return t if t.tzinfo else t.astimezone()


def age_hours(text):
    t = parse_time(text)
    return None if t is None else (dt.datetime.now().astimezone() - t).total_seconds() / 3600.0


def sha_text(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def canon(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def short(text, n=160):
    text = " ".join(str(text or "").split())
    return text if len(text) <= n else text[:n - 3] + "..."


def config():
    try:
        given = json.loads((rt.runtime_root() / "config.json").read_text(encoding="utf-8")).get("infrastructure") or {}
    except (OSError, ValueError, AttributeError):
        given = {}
    out = dict(DEFAULTS)
    for k, v in given.items() if isinstance(given, dict) else ():
        if k in out and isinstance(v, int) and not isinstance(v, bool) and v > 0:
            out[k] = min(v, CEILINGS[k])
    return out


# ---------- secrets ----------

def secret_in(text):
    return any(p.search(str(text or "")) for p in SECRETS)


def redact(text):
    out = str(text or "")
    for p in SECRETS:
        out = p.sub("[REDACTED]", out)
    return out


def no_secrets(obj, where):
    """Refuse a structure holding a value that looks like a secret, or a field named like one."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            if SECRET_KEYS.match(str(k)):
                raise Refused("REFUSED: %s has a field named %r; AgentCore stores where a secret lives (a credential "
                              "reference), never the secret" % (where, k))
            no_secrets(v, where)
    elif isinstance(obj, list):
        for v in obj:
            no_secrets(v, where)
    elif isinstance(obj, str) and secret_in(obj):
        raise Refused("REFUSED: %s holds a value that looks like a secret (a key, token, password or a connection "
                      "string with credentials); nothing was recorded" % where)


# ---------- places, locking, files ----------

def base():
    return rt.identity()["project_dir"] / "infra"


def project_root():
    return rt.identity()["worktree_path"]


def ensure(folder):
    return rt.ensure_project_dir(folder)


class Lock(rt.FileLock):
    """One writer per project registry at a time (rt.FileLock: held through the operating system, never broken by
    age, so an active writer keeps it until it has finished; released by the operating system if it crashes)."""

    def __init__(self, wait=20.0):
        super().__init__(None, wait, "the infrastructure registry")

    def __enter__(self):
        ensure(base())
        self.path = str(base() / ".lock")
        try:
            return super().__enter__()
        except rt.LockTimeout as e:
            raise Refused(str(e))


def atomic_write(path, text):
    path = Path(path)
    ensure(path.parent)
    rt.atomic_write(path, text)


def write_once(path, text):
    path = Path(path)
    if path.exists():
        raise Refused("REFUSED: %s exists; records are written once" % path.as_posix())
    atomic_write(path, text)


_ACCESS = []


def access():
    """The project's read policy as the knowledge engine applies it (Read() deny rules, `K exclude`)."""
    if not _ACCESS:
        from agentcore_knowledge import workflows_module
        root = project_root()
        _ACCESS.append(workflows_module().Access(root, rt.discovery_settings(root)["exclude"]))
    return _ACCESS[0]


def project_rel(path_text, what):
    """A project-relative path that exists and the read policy allows; refuses anything else."""
    text = str(path_text or "").strip().replace("\\", "/")
    if not text or text.startswith("/") or re.match(r"^[A-Za-z]:", text) or ".." in text.split("/") \
            or not re.match(r"^[A-Za-z0-9_./@+-]+$", text):
        raise Refused("REFUSED: %s %r is not a plain path relative to the project" % (what, path_text))
    parts = text.split("/")
    if any(part in ("", ".") or part.endswith((".", " ")) for part in parts):
        raise Refused("REFUSED: %s %r is not in its plain form (no empty or '.' parts, no trailing dot)"
                      % (what, path_text))
    acc = access()
    # the spelling as written, then where it really leads (links and junctions), before any byte is read
    why = "denied by a Read rule" if acc.everything else acc.why_file(text)
    if why:
        raise Refused("REFUSED: %s %s is excluded or Read-denied in this project (%s); AgentCore does not read it"
                      % (what, text, why))
    return text


def read_input(path_text):
    """A file a command may read: inside the project (read policy applies) or this project's runtime folder."""
    p = Path(path_text).expanduser()
    p = (p if p.is_absolute() else Path.cwd() / p).resolve()
    root, pdir = project_root().resolve(), rt.identity()["project_dir"].resolve()
    if p == pdir or pdir in p.parents:
        pass
    elif p == root or root in p.parents:
        project_rel(p.relative_to(root).as_posix(), "file")
    else:
        raise Refused("REFUSED: %s is outside this project and its AgentCore runtime folder; AgentCore reads no other "
                      "project's or client's files" % p.as_posix())
    if not p.is_file():
        raise Refused("REFUSED: no file %s" % p.as_posix())
    if p.stat().st_size > 1024 * 1024:
        raise Refused("REFUSED: %s is larger than 1 MiB; give metadata, not whole documents" % p.as_posix())
    return p.read_text(encoding="utf-8", errors="replace")


def blocks(text, tag):
    """The JSON of every ```<tag> fenced block, or the whole text when it is plain JSON."""
    found = re.findall(r"```%s[^\n]*\n(.*?)```" % re.escape(tag), text or "", re.S)
    if not found:
        stripped = (text or "").strip()
        if stripped.startswith("{") or stripped.startswith("["):
            found = [stripped]
    out = []
    for raw in found:
        try:
            data = json.loads(raw)
        except json.JSONDecodeError as e:
            raise Refused("REFUSED: a %s block is not valid JSON (%s)" % (tag, e))
        out.extend(data if isinstance(data, list) else [data])
    if not out or any(not isinstance(x, dict) for x in out):
        raise Refused("REFUSED: give JSON objects, or ```%s fenced blocks of them" % tag)
    return out


def user_words(text, what):
    text = (text or "").strip()
    if not text:
        raise Refused("REFUSED: %s needs --user with the user's own words, verbatim" % what)
    if len(text) > MAX_TEXT:
        raise Refused("REFUSED: quote only the user's words that decide it (under %d characters)" % MAX_TEXT)
    if secret_in(text):
        raise Refused("REFUSED: the quoted words look like they hold a secret; quote the decision, not the secret")
    return text


# ---------- registry ----------

def reg_path():
    return base() / "registry.json"


def load_registry(required=True):
    p = reg_path()
    if not p.is_file():
        if required:
            raise Refused("REFUSED: this project has no infrastructure registry; start one with `init --client ID "
                          "--project ID --user '[the user's words]'`")
        return None
    return json.loads(p.read_text(encoding="utf-8"))


def save_registry(reg):
    reg["updated"] = now()
    atomic_write(reg_path(), json.dumps(reg, ensure_ascii=False, indent=1) + "\n")


def record_sha(rec):
    return sha_text(canon({k: v for k, v in rec.items() if k in RECORD_FIELDS}))


def find_record(reg, rid):
    rec = (reg.get("records") or {}).get(rid)
    if rec is None:
        raise Refused("REFUSED: no infrastructure record %r in this project's registry (record list)" % rid)
    return rec


def verification(reg, rec):
    """(state, detail): verified, stale (changed since, or too old) or unverified."""
    v = rec.get("verification") or {}
    if v.get("status") != "verified":
        return "unverified", "never confirmed"
    if v.get("sha") != record_sha(rec):
        return "stale", "the record changed after it was verified on %s" % (v.get("at") or "?")[:10]
    age = age_hours(v.get("at"))
    limit = config()["max_verification_age_days"]
    if age is None or age > limit * 24:
        return "stale", "verified %s, more than %d days ago" % ((v.get("at") or "?")[:10], limit)
    return "verified", "confirmed %s by %s" % (v["at"][:10], v.get("by") or "the user")


def clean_list(value, field, pattern=NAME, limit=50):
    if value is None:
        return []
    if not isinstance(value, list) or len(value) > limit:
        raise Refused("REFUSED: %s is a list of at most %d values" % (field, limit))
    out = []
    for v in value:
        if not isinstance(v, str) or not pattern.match(v):
            raise Refused("REFUSED: %s value %r is not a plain name" % (field, v))
        out.append(v)
    return out


def clean_text_list(value, field, limit=30):
    if value is None:
        return []
    if isinstance(value, str):
        value = [value]
    if not isinstance(value, list) or len(value) > limit or any(not isinstance(v, str) for v in value):
        raise Refused("REFUSED: %s is a list of at most %d short texts" % (field, limit))
    out = [" ".join(v.split()) for v in value if v.strip()]
    if any(len(v) > 600 for v in out):
        raise Refused("REFUSED: keep each %s entry under 600 characters" % field)
    return out


def config_ref(text):
    """A configuration reference: a project path (read policy applies) or `remote:/path` (a label, never read)."""
    if not isinstance(text, str):
        raise Refused("REFUSED: a config_refs entry is a string")
    if text.startswith("remote:"):
        if not re.match(r"^remote:/[A-Za-z0-9_./@+-]{1,250}$", text) or ".." in text:
            raise Refused("REFUSED: %r is not a plain remote:/path label" % text)
        return text
    return project_rel(text, "config reference")


def normalize_record(raw, header, user=None, old=None):
    no_secrets(raw, "record %s" % raw.get("id"))
    unknown = set(raw) - RECORD_FIELDS
    if unknown:
        raise Refused("REFUSED: unknown record field(s) %s; fields: %s" % (", ".join(sorted(unknown)),
                                                                        ", ".join(sorted(RECORD_FIELDS))))
    rid = raw.get("id")
    if not isinstance(rid, str) or not REC_ID.match(rid):
        raise Refused("REFUSED: a record id is 2-48 lowercase letters, digits and hyphens (%r)" % rid)
    for key in ("client", "project"):
        given = raw.get(key, header[key])
        if given != header[key]:
            raise Refused("REFUSED: record %s names %s %r, but this project's registry belongs to %s %r; records are "
                          "never moved between clients or projects" % (rid, key, given, key, header[key]))
    env = raw.get("environment", "unknown")
    if env not in ENVIRONMENTS:
        raise Refused("REFUSED: environment is one of %s" % ", ".join(ENVIRONMENTS))
    rec = {"id": rid, "client": header["client"], "project": header["project"], "environment": env}
    kind = raw.get("kind")
    if kind not in KINDS:
        raise Refused("REFUSED: record %s needs kind, one of %s" % (rid, ", ".join(KINDS)))
    rec["kind"] = kind
    comp = raw.get("component")
    if not isinstance(comp, str) or not NAME.match(comp):
        raise Refused("REFUSED: record %s needs component: the application or component it serves (a plain name)" % rid)
    rec["component"] = comp
    for key in ("name", "provider", "deploy_method", "owner"):
        if raw.get(key) is not None:
            if not isinstance(raw[key], str) or len(raw[key]) > 120:
                raise Refused("REFUSED: %s is a short text" % key)
            rec[key] = " ".join(raw[key].split())
    for key in ("stack", "services", "checks", "certificates", "backups", "mounts", "resources", "playbooks"):
        if raw.get(key) is not None:
            rec[key] = clean_list(raw[key], key, NAME if key != "mounts" else re.compile(r"^/[A-Za-z0-9_./-]{0,120}$"))
    if raw.get("depends_on") is not None:
        rec["depends_on"] = clean_list(raw["depends_on"], "depends_on", REC_ID)
    if raw.get("capabilities") is not None:
        caps = clean_list(raw["capabilities"], "capabilities")
        bad = [c for c in caps if c not in CATALOGUE]
        if bad:
            raise Refused("REFUSED: %s are not typed operations (capabilities lists them); nothing else is ever "
                          "allowed" % ", ".join(bad))
        rec["capabilities"] = caps
    if raw.get("config_refs") is not None:
        rec["config_refs"] = [config_ref(c) for c in clean_text_list(raw["config_refs"], "config_refs", 50)]
    if raw.get("credential_refs") is not None:
        refs = clean_text_list(raw["credential_refs"], "credential_refs", 20)
        for r in refs:
            if not CRED_REF.match(r):
                raise Refused("REFUSED: credential reference %r is not SCHEME:LOCATOR with an approved secret store "
                              "scheme (vault, 1password, bitwarden, keepass, aws-sm, aws-ssm, azure-kv, gcp-sm, doppler, "
                              "sops, ci-secret, env-name, k8s-secret, other); it names where a secret lives, never its "
                              "value" % r)
        rec["credential_refs"] = refs
    if raw.get("decisions") is not None:
        rec["decisions"] = [project_rel(d, "decision record") for d in clean_text_list(raw["decisions"], "decisions", 10)]
    if raw.get("risks") is not None:
        rec["risks"] = clean_text_list(raw["risks"], "risks", 10)
    if raw.get("notes") is not None:
        rec["notes"] = short(raw["notes"], 300)
    if raw.get("retired") is not None:
        rec["retired"] = bool(raw["retired"])
    if old is not None and old.get("environment") != env and old.get("environment") != "unknown":
        user_words(user, "reclassifying %s from %s to %s" % (rid, old.get("environment"), env))
    # environment identity: explicit (the user's words) or verified from an authorised configuration file
    src = raw.get("env_source")
    if env != "unknown":
        if src == "user":
            if old is None or old.get("environment") != env or old.get("env_source") != "user":
                user_words(user, "an environment classification given by the user")
        elif isinstance(src, str) and src.startswith("config:"):
            rel = project_rel(src[len("config:"):], "environment source")
            p = project_root() / rel
            if not p.is_file():
                raise Refused("REFUSED: environment source %s does not exist" % rel)
            if not re.search(r"(?i)\b%s\b" % re.escape(env), p.read_text(encoding="utf-8", errors="replace")[:262144]):
                raise Refused("REFUSED: %s does not name the environment %r; classify it as unknown or quote the "
                              "user's words (env_source user)" % (rel, env))
            src = "config:" + rel
        else:
            raise Refused("REFUSED: record %s says environment %s without env_source: use `user` (with --user quoting "
                          "the user's words) or `config:PATH` (a project file that names it); otherwise it is unknown"
                          % (rid, env))
        rec["env_source"] = src
    return rec


def cmd_init(client, project, company, user):
    if not IDENT.match(client or "") or not IDENT.match(project or "") or (company and not IDENT.match(company)):
        raise Refused("REFUSED: client, project and company ids are 2-48 lowercase letters, digits and hyphens")
    words = user_words(user, "starting an infrastructure registry")
    with Lock():
        reg = load_registry(required=False)
        if reg is not None:
            h = reg["header"]
            if (h["client"], h["project"], h.get("company")) == (client, project, company or h.get("company")):
                print("UNCHANGED: the registry already belongs to client %s, project %s" % (client, project))
                return 0
            raise Refused("REFUSED: this project's registry belongs to client %s, project %s; a registry is never "
                          "moved to another client or project" % (h["client"], h["project"]))
        info = rt.identity()
        reg = {"schema": 1, "header": {"client": client, "project": project, "company": company,
                                       "project_key": info["project_key"], "created": now(), "user": words},
               "records": {}, "contexts": [], "baselines": {}, "crypto": {}}
        save_registry(reg)
        journal_append("registry", action="init", client=client, project=project)
    print("REGISTRY: client %s, project %s (%s)" % (client, project, reg_path().as_posix()))
    return 0


def cmd_record_add(text, user):
    items = blocks(text, "agentcore-record")
    with Lock():
        reg = load_registry()
        header = reg["header"]
        changed = []
        for raw in items:
            old = reg["records"].get(raw.get("id"))
            rec = normalize_record(raw, header, user, old)
            for dep in rec.get("depends_on", []):
                if dep not in reg["records"] and dep not in {i.get("id") for i in items}:
                    raise Refused("REFUSED: %s depends on %s, which is not in this registry" % (rec["id"], dep))
            sha = record_sha(rec)
            if old is not None and record_sha(old) == sha:
                print("UNCHANGED: %s" % rec["id"])
                continue
            rec["verification"] = (old or {}).get("verification") or {"status": "unverified"}
            rec["added"] = (old or {}).get("added") or now()
            rec["updated"] = now()
            reg["records"][rec["id"]] = rec
            changed.append((rec, sha, old is not None))
        if changed:
            save_registry(reg)
            for rec, sha, replaced in changed:
                journal_append("registry", action="replace" if replaced else "add", target=rec["id"],
                               environment=rec["environment"], record_sha256=sha)
                print("RECORD %s %s (%s, %s): %s" % (rec["id"], "replaced" if replaced else "added", rec["environment"],
                                                    rec["kind"], verification(reg, rec)[0]))
    return 0


def cmd_record_verify(rid, user, evidence):
    words = user_words(user, "confirming an infrastructure record")
    with Lock():
        reg = load_registry()
        rec = find_record(reg, rid)
        if rec["environment"] == "unknown":
            raise Refused("REFUSED: %s is in an unknown environment; classify it first (record add with environment "
                          "and env_source)" % rid)
        rec["verification"] = {"status": "verified", "at": now(), "by": "user", "words": words,
                               "evidence": short(redact(evidence), 300) if evidence else "", "sha": record_sha(rec)}
        save_registry(reg)
        journal_append("registry", action="verify", target=rid, environment=rec["environment"],
                       record_sha256=record_sha(rec), evidence=rec["verification"]["evidence"])
    print("VERIFIED %s (%s), %s" % (rid, rec["environment"], rec["verification"]["at"]))
    return 0


def record_lines(reg, rec):
    state, detail = verification(reg, rec)
    lines = ["%s | %s | %s | component %s | %s (%s)%s" % (rec["id"], rec["environment"], rec["kind"], rec["component"],
                                                          state, detail, " | RETIRED" if rec.get("retired") else "")]
    for key in ("name", "provider", "stack", "services", "checks", "certificates", "backups", "mounts", "resources",
                "depends_on", "config_refs", "deploy_method", "owner", "capabilities", "credential_refs", "playbooks",
                "env_source", "risks", "decisions", "notes"):
        if rec.get(key):
            v = rec[key]
            lines.append("  %s: %s" % (key, ", ".join(v) if isinstance(v, list) else v))
    lines.append("  record sha256 %s" % record_sha(rec))
    return lines


def cmd_record_list(env):
    reg = load_registry()
    recs = [r for r in reg["records"].values() if not env or r["environment"] == env]
    print("Registry: client %s, project %s: %d record(s)" % (reg["header"]["client"], reg["header"]["project"],
                                                           len(recs)))
    for r in sorted(recs, key=lambda r: (ENVIRONMENTS.index(r["environment"]), r["id"])):
        print(record_lines(reg, r)[0])
    return 0


def cmd_record_show(rid):
    reg = load_registry()
    print("\n".join(record_lines(reg, find_record(reg, rid))))
    return 0


# ---------- context sources ----------

def sensitive(p):
    posix = p.as_posix().lower()
    return any("/" + s + "/" in posix + "/" for s in SENSITIVE_PARTS) or SENSITIVE_NAMES.search(p.name)


def cmd_context_register(layer, path_text, scope, provenance, user, verified_by):
    if layer not in LAYERS:
        raise Refused("REFUSED: --layer is one of %s (the core's own policies are always first)" % ", ".join(LAYERS))
    provenance = " ".join((provenance or "").split())
    if not provenance or len(provenance) > 300:
        raise Refused("REFUSED: --provenance says where the source comes from and who keeps it (under 300 characters)")
    scope = (scope or "").strip()
    if layer in ("component", "environment"):
        if not scope or not (NAME.match(scope) and (layer != "environment" or scope in ENVIRONMENTS)):
            raise Refused("REFUSED: --scope names the %s it applies to%s" % (
                layer, " (%s)" % ", ".join(ENVIRONMENTS) if layer == "environment" else ""))
    else:
        scope = scope or "*"
    p = Path(path_text).expanduser()
    p = (p if p.is_absolute() else Path.cwd() / p).resolve()
    root = project_root().resolve()
    if not p.is_file() or p.suffix.lower() not in CONTEXT_SUFFIXES:
        raise Refused("REFUSED: a context source is one existing file (%s), never a folder: AgentCore reads no parent "
                      "folders, sibling repositories or other projects" % ", ".join(CONTEXT_SUFFIXES))
    # Placement and the read policy come before any byte of the file is read.
    inside = p == root or root in p.parents
    if layer in ("project", "component", "environment") and not inside:
        raise Refused("REFUSED: a %s context source lives in this project" % layer)
    if inside:
        shown = project_rel(p.relative_to(root).as_posix(), "context source")
    else:
        if layer not in ("company", "client"):
            raise Refused("REFUSED: only company and client context may live outside the project")
        user_words(user, "registering a %s context source outside the project" % layer)
        if rt.identity()["runtime_root"] in p.parents:
            raise Refused("REFUSED: runtime state is never a context source")
        shown = p.as_posix()
    if p.stat().st_size > 256 * 1024:
        raise Refused("REFUSED: a context source stays under 256 KiB")
    if sensitive(p) or secret_in(p.read_text(encoding="utf-8", errors="replace")[:262144]):
        raise Refused("REFUSED: %s looks like a credential or secret store, or holds a secret; it is never a context "
                      "source" % p.name)
    words = user_words(user, "registering a context source") if user else ""
    with Lock():
        reg = load_registry()
        if layer == "client" and not inside and reg["header"]["client"] not in p.as_posix().lower():
            print("note: the path does not contain the client id %r; check that it is this client's context"
                  % reg["header"]["client"], file=sys.stderr)
        for c in reg["contexts"]:
            if c["path"] == shown and c["layer"] == layer and c["scope"] == scope:
                raise Refused("REFUSED: already registered as %s" % c["id"])
        cid = "CTX-%d" % (len(reg["contexts"]) + 1)
        entry = {"id": cid, "layer": layer, "path": shown, "inside_project": inside, "scope": scope,
                 "provenance": provenance, "sha256": hashlib.sha256(p.read_bytes()).hexdigest(),
                 "verification": ("verified: " + short(verified_by, 200)) if verified_by else "unverified",
                 "registered": now(), "user": words}
        reg["contexts"].append(entry)
        save_registry(reg)
        journal_append("context", action="register", context=cid, layer=layer, path=shown, scope=scope,
                       sha256=entry["sha256"])
    print("CONTEXT %s: %s %s (scope %s)" % (cid, layer, shown, scope))
    return 0


def context_entries(reg, component=None, environment=None):
    out = []
    root = project_root()
    for c in reg.get("contexts") or []:
        if c["layer"] == "component" and (not component or c["scope"] != component):
            continue
        if c["layer"] == "environment" and (not environment or c["scope"] != environment):
            continue
        p = root / c["path"] if c["inside_project"] else Path(c["path"])
        try:
            if c["inside_project"]:
                project_rel(c["path"], "context source")
            state = "current" if hashlib.sha256(p.read_bytes()).hexdigest() == c["sha256"] else \
                "CHANGED since registration: re-check it"
        except (OSError, Refused) as e:
            state = "UNAVAILABLE: %s" % short(e, 100)
        out.append((LAYERS.index(c["layer"]), c, state))
    out.sort(key=lambda x: (x[0], x[1]["id"]))
    return out


def cmd_context_list(component, environment):
    reg = load_registry()
    print("Context, in precedence order (later layers refine earlier ones and never override a security policy, an "
          "access restriction, an approval gate or a higher-priority instruction; Claude Code's own instruction "
          "precedence is unchanged):")
    print("  0 core      AgentCore's operating rules and gates (the plugin)")
    for n, c, state in context_entries(reg, component, environment):
        print("  %d %-9s %s %s | scope %s | %s | %s | %s" % (n + 1, c["layer"], c["id"], c["path"], c["scope"],
                                                             c["provenance"], c["verification"], state))
    if environment == "unknown":
        print("  the environment is unknown: treat the target as production until it is identified")
    return 0


# ---------- the journal ----------

def journal_path():
    return base() / "journal.jsonl"


def journal_entries():
    p = journal_path()
    if not p.is_file():
        return []
    out = []
    for raw in p.read_text(encoding="utf-8").splitlines():
        if raw.strip():
            try:
                out.append(json.loads(raw))
            except json.JSONDecodeError:
                out.append({"corrupt": raw[:80]})
    return out


def entry_hash(e):
    return sha_text(canon({k: v for k, v in e.items() if k != "hash"}))


def journal_append(kind, **fields):
    """Append one entry, chained to the previous one by its hash. Callers hold the Lock."""
    ensure(base())
    entries = journal_entries()
    prev = entries[-1].get("hash", "") if entries else ""
    e = {"seq": len(entries) + 1, "at": now(), "kind": kind, "prev": prev}
    for k, v in fields.items():
        if v is not None:
            e[k] = v
    no_secrets(e, "a journal entry")
    e["hash"] = entry_hash(e)
    line = (json.dumps(e, ensure_ascii=False) + "\n").encode("utf-8")
    fd = os.open(str(journal_path()), os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
    try:
        os.write(fd, line)
    finally:
        os.close(fd)
    atomic_write(base() / "journal.head", "%d %s\n" % (e["seq"], e["hash"]))
    return e


def journal_check():
    """(ok, detail): the chain, the sequence and the head file agree."""
    entries = journal_entries()
    prev = ""
    for n, e in enumerate(entries, 1):
        if "corrupt" in e:
            return False, "entry %d is not valid JSON" % n
        if e.get("seq") != n or e.get("prev") != prev or e.get("hash") != entry_hash(e):
            return False, "entry %d does not match its hash or its predecessor (edited, removed or reordered)" % n
        prev = e["hash"]
    head = base() / "journal.head"
    if entries:
        try:
            seq, h = head.read_text(encoding="utf-8").split()
        except (OSError, ValueError):
            return False, "journal.head is missing or unreadable"
        if int(seq) != len(entries) or h != prev:
            return False, "journal.head names entry %s; the journal ends at %d (entries removed or added)" % (seq,
                                                                                                         len(entries))
    return True, "%d entr%s, chain intact" % (len(entries), "y" if len(entries) == 1 else "ies")


def cmd_journal_verify():
    ok, detail = journal_check()
    print("JOURNAL %s: %s (a local record, not an independently controlled immutable audit log)"
          % ("INTACT" if ok else "BROKEN", detail))
    return 0 if ok else 1


def cmd_journal_show(op, limit):
    entries = [e for e in journal_entries() if not op or e.get("op") == op]
    for e in entries[-limit:]:
        facts = {k: v for k, v in e.items() if k not in ("seq", "at", "kind", "prev", "hash")}
        print("%d %s %-11s %s" % (e.get("seq", 0), e.get("at", "?"), e.get("kind", "?"), short(canon(facts), 400)))
    return 0


# ---------- playbooks ----------

def split_list(text):
    return [x.strip() for x in (text or "").split(",") if x.strip()]


def playbooks():
    out = {}
    for f in sorted(PLAYBOOK_DIR.glob("*.md")):
        text = f.read_text(encoding="utf-8")
        m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
        if not m:
            continue
        fm = dict(line.split(":", 1) for line in m.group(1).splitlines() if ":" in line)
        fm = {k.strip(): v.strip() for k, v in fm.items()}
        if "capabilities" not in fm:
            continue
        out[fm.get("name", f.stem)] = {"name": fm.get("name", f.stem), "title": fm.get("title", ""),
                                       "summary": fm.get("summary", ""), "path": f,
                                       "capabilities": split_list(fm.get("capabilities")),
                                       "changes": split_list(fm.get("changes")),
                                       "environments": split_list(fm.get("environments")) or list(ENVIRONMENTS),
                                       "approval": fm.get("approval", "")}
    return out


def cmd_playbook(name):
    books = playbooks()
    if not name:
        for b in books.values():
            print("%-24s %s" % (b["name"], b["summary"]))
        print("governance protocol: %s" % (PLAYBOOK_DIR / "governance.md").as_posix())
        return 0
    b = books.get(name)
    if b is None:
        raise Refused("REFUSED: no infrastructure playbook %r (%s)" % (name, ", ".join(books)))
    print("%s: %s\n  file: %s\n  read-only operations: %s\n  change operations it may plan: %s\n  environments: %s\n"
          "  approval: %s" % (b["name"], b["title"], b["path"].as_posix(), ", ".join(b["capabilities"]) or "none",
                              ", ".join(b["changes"]) or "none", ", ".join(b["environments"]), b["approval"]))
    return 0


def cmd_capabilities():
    print("Typed operations (deny by default: a record allows only those it lists in capabilities):")
    for name, (kind, params, summary) in CATALOGUE.items():
        ps = ", ".join("%s%s:%s" % (p, "" if req else "?", t) for p, (t, req) in params.items()) or "-"
        executor = "local in-process (local environment only)" if name in LOCAL_EXECUTOR else "none: simulated or " \
            "handed over" if kind == "read" else "none: planned, approved, handed over; never executed here"
        print("  %-21s %-6s %-50s params %s | executor %s" % (name, kind, summary, ps, executor))
    print("Remote execution is not part of this release: it needs a separately approved, restricted execution "
          "service (governance.md, 'External execution boundary').")
    return 0


# ---------- operations ----------

def ops_dir():
    return base() / "ops"


def op_ids():
    d = ops_dir()
    return sorted((int(m.group(1)) for m in (re.match(r"^OP-(\d+)\.json$", p.name) for p in d.glob("OP-*.json")) if m)
                  if d.is_dir() else [])


def load_op(oid):
    if not re.match(r"^OP-\d{1,6}$", oid or ""):
        raise Refused("REFUSED: %r is not an operation id (OP-n)" % oid)
    p = ops_dir() / (oid + ".json")
    if not p.is_file():
        raise Refused("REFUSED: no operation %s in this project" % oid)
    text = p.read_text(encoding="utf-8")
    op = json.loads(text)
    op["_sha"] = hashlib.sha256(text.encode("utf-8")).hexdigest()
    return op


def op_events(oid, entries=None):
    return [e for e in (entries if entries is not None else journal_entries()) if e.get("op") == oid]


def kind_of(op):
    return CATALOGUE[op["operation"]][0]


def risk_of(op):
    env, kind = op["environment"], kind_of(op)
    if kind == "read":
        level = {"local": 0, "development": 0, "testing": 0, "staging": 0, "production": 1, "unknown": 2}[env]
    else:
        level = {"local": 1, "development": 1, "testing": 1, "staging": 2, "production": 3, "unknown": 3}[env]
        if op["operation"] in DESTRUCTIVE:
            level = min(3, level + 1)
    return ("low", "medium", "high", "critical")[level]


def approval_required(op):
    return kind_of(op) == "change" or op["environment"] != "local"


def check_params(op, rec):
    params = op.get("params") or {}
    if not isinstance(params, dict):
        raise Refused("REFUSED: params is an object")
    schema = CATALOGUE[op["operation"]][1]
    unknown = set(params) - set(schema)
    if unknown:
        raise Refused("REFUSED: %s takes no parameter %s (it takes: %s)" % (op["operation"], ", ".join(sorted(unknown)),
                                                                           ", ".join(schema) or "none"))
    for name, (typ, req) in schema.items():
        if name not in params:
            if req:
                raise Refused("REFUSED: %s needs the parameter %s" % (op["operation"], name))
            continue
        v = params[name]
        if typ.startswith("int:"):
            lo, hi = (int(x) for x in typ.split(":")[1:])
            if not isinstance(v, int) or isinstance(v, bool) or not lo <= v <= hi:
                raise Refused("REFUSED: %s is a whole number from %d to %d" % (name, lo, hi))
            continue
        if not isinstance(v, str):
            raise Refused("REFUSED: %s is a string" % name)
        if typ == "version" and not VERSION.match(v):
            raise Refused("REFUSED: %s %r is not a plain version or name" % (name, v))
        if typ == "sha256" and not SHA.match(v):
            raise Refused("REFUSED: %s is a lowercase sha256" % name)
        if typ == "component" and v != rec["component"]:
            raise Refused("REFUSED: %s serves component %s, not %r" % (rec["id"], rec["component"], v))
        if typ == "config" and v not in (rec.get("config_refs") or []):
            raise Refused("REFUSED: %r is not one of %s's config_refs" % (v, rec["id"]))
        if typ in REF_LISTS and v not in (rec.get(REF_LISTS[typ]) or []):
            raise Refused("REFUSED: %s %r is not listed in %s's %s; unlisted targets are never addressed"
                          % (typ, v, rec["id"], REF_LISTS[typ]))
    return params


def normalize_op(raw, reg):
    no_secrets(raw, "the operation request")
    unknown = set(raw) - OP_FIELDS
    if unknown:
        raise Refused("REFUSED: unknown operation field(s) %s" % ", ".join(sorted(unknown)))
    rec = find_record(reg, raw.get("target"))
    if rec.get("retired"):
        raise Refused("REFUSED: %s is retired" % rec["id"])
    name = raw.get("operation")
    if name not in CATALOGUE:
        raise Refused("REFUSED: %r is not a typed operation (capabilities lists them); AgentCore has no generic command "
                      "execution" % name)
    if raw.get("environment") not in ENVIRONMENTS:
        raise Refused("REFUSED: the request must state the environment, one of %s" % ", ".join(ENVIRONMENTS))
    op = {"target": rec["id"], "environment": raw["environment"], "operation": name}
    op["params"] = check_params(dict(raw, **op), rec)
    for key in CHANGE_FIELDS[4:] + ("reason",):
        if key in LIST_FIELDS:
            if raw.get(key) is not None:
                op[key] = clean_text_list(raw[key], key)
        elif raw.get(key) is not None:
            if not isinstance(raw[key], str) or len(raw[key]) > MAX_TEXT:
                raise Refused("REFUSED: %s is a text under %d characters" % (key, MAX_TEXT))
            op[key] = " ".join(raw[key].split())
    if raw.get("playbook"):
        if raw["playbook"] not in playbooks():
            raise Refused("REFUSED: no infrastructure playbook %r" % raw["playbook"])
        op["playbook"] = raw["playbook"]
    if raw.get("supersedes"):
        load_op(raw["supersedes"])
        op["supersedes"] = raw["supersedes"]
    return op


ROLLBACK_NONE = re.compile(r"(?i)^\s*(none|n/?a|not possible|no rollback|impossible|-)\s*\.?\s*$")


def missing_fields(op):
    need = READ_FIELDS if kind_of(op) == "read" else CHANGE_FIELDS
    miss = [f for f in need if not op.get(f)]
    if kind_of(op) == "change" and op.get("rollback") and all(ROLLBACK_NONE.match(x) for x in op["rollback"]):
        miss.append("rollback (none given)")
    return miss


def ledger_info(ledger, tid):
    """Facts about a Concierge task from its ledger (this worktree's sessions only)."""
    folder = rt.session_folder(Path(ledger).parent)
    task = None
    for raw in (folder / "tasks.jsonl").read_text(encoding="utf-8").splitlines():
        try:
            t = json.loads(raw)
        except json.JSONDecodeError:
            continue
        if isinstance(t, dict) and t.get("id") == tid:
            task = t
    if task is None:
        raise Refused("REFUSED: no task %s in ledger %s" % (tid, (folder / "tasks.jsonl").as_posix()))
    try:
        mode = json.loads((folder / "budget.json").read_text(encoding="utf-8")).get("mode")
    except (OSError, ValueError):
        mode = None
    meta = json.loads((folder / "session.json").read_text(encoding="utf-8"))
    return {"session": folder.name, "folder": folder, "task": tid, "revision": task.get("revision", 1),
            "attempts": task.get("attempts", 0), "status": task.get("status"), "mode": mode,
            "infra": task.get("infra"), "request": meta.get("request") or meta.get("goal") or ""}


def ledger_of(op):
    lb = op.get("ledger")
    if not lb:
        return None
    try:
        return ledger_info(Path(lb["folder"]) / "tasks.jsonl", lb["task"])
    except (Refused, PlaceError, OSError, ValueError) as e:
        return {"error": str(e)}


def observations_dir():
    return base() / "observations"


def observations(target=None):
    d = observations_dir()
    out = []
    for p in sorted(d.glob("OBS-*.json"), key=lambda p: int(p.stem.split("-")[1])) if d.is_dir() else []:
        o = json.loads(p.read_text(encoding="utf-8"))
        if target is None or o.get("target") == target:
            out.append(o)
    return out


def latest_observation(target):
    obs = observations(target)
    return max(obs, key=lambda o: (parse_time(o["observed_at"]) or dt.datetime.min.replace(tzinfo=dt.timezone.utc),
                                   int(o["id"].split("-")[1]))) if obs else None


def binding(reg, op, entries=None):
    """Everything an approval binds to; any change makes the approval invalid."""
    rec = find_record(reg, op["target"])
    obs = latest_observation(op["target"])
    base_ = (reg.get("baselines") or {}).get(op["target"])
    lg = ledger_of(op)
    return {"op": op["id"], "payload_sha256": op["_sha"], "target": op["target"], "environment": op["environment"],
            "record_environment": rec["environment"], "record_sha256": record_sha(rec),
            "record_verification": (rec.get("verification") or {}).get("at"), "operation": op["operation"],
            "params": op["params"], "playbook": op.get("playbook"),
            "revision": (lg or {}).get("revision") if lg and "error" not in lg else None,
            "state_sha256": sha_text(canon([obs and obs["id"], obs and obs["sha256"], base_ and base_["sha256"]]))}


def review_body(reg, op):
    rec = find_record(reg, op["target"])
    b = binding(reg, op)
    obs = latest_observation(op["target"])
    state, detail = verification(reg, rec)
    lines = ["# Infrastructure operation review: %s" % op["id"], "",
             "- Exact target: %s (%s, component %s%s)" % (rec["id"], rec["kind"], rec["component"],
                                                         ", " + rec["name"] if rec.get("name") else ""),
             "- Environment: %s (registry: %s, source %s)" % (op["environment"], rec["environment"],
                                                              rec.get("env_source") or "none"),
             "- Target identity: %s (%s)" % (state, detail),
             "- Intended operation: %s (%s) with %s" % (op["operation"], kind_of(op), canon(op["params"])),
             "- Risk: %s%s" % (risk_of(op), " (destructive)" if op["operation"] in DESTRUCTIVE else ""),
             "- Reason: %s" % (op.get("reason") or "MISSING")]
    if kind_of(op) == "change":
        lines += ["- Expected effect: %s" % (op.get("expected_effect") or "MISSING"),
                  "- Affected services: %s" % (", ".join(op.get("affected_services") or []) or "MISSING"),
                  "- Current state: %s" % (op.get("current_state") or "MISSING"),
                  "- Desired state: %s" % (op.get("desired_state") or "MISSING")]
        for key, title in (("risks", "Risks"), ("preconditions", "Preconditions"), ("steps", "Operation sequence"),
                           ("verification", "Verification plan"), ("rollback", "Rollback or recovery plan"),
                           ("stop_conditions", "Stop conditions")):
            lines += ["", "## " + title, ""] + (["- " + x for x in op.get(key) or []] or ["- MISSING"])
        lines += ["", "A written rollback is a plan, not a tested recovery: it is not guaranteed."]
    lines += ["", "## Observed state", "",
              ("- latest observation %s, observed %s, source %s%s" % (obs["id"], obs["observed_at"], obs["source"],
                                                                      " (synthetic fixture)" if obs["source"] ==
                                                                      "fixture" else "")) if obs else
              "- no observation of this target: its current state is not verified",
              "", "## Exact approved operation payload", "", "```json", canon({k: op[k] for k in (
                  "target", "environment", "operation", "params")}), "```", "",
              "## Binding", "",
              "- payload sha256 %s | record sha256 %s | state sha256 %s | requirement revision %s | playbook %s"
              % (b["payload_sha256"], b["record_sha256"], b["state_sha256"], b["revision"], b["playbook"]),
              "", "AgentCore 0.8.0 executes no remote operation. With a valid approval it hands this operation over "
              "for the user to carry out outside AgentCore; the request that started the work, an Observer CLEAR "
              "and a Judge APPROVED are not this approval."]
    return "\n".join(lines) + "\n"


def approval_state(reg, op, entries=None):
    """(state, reasons): none, valid, stale, invalid or used."""
    evs = op_events(op["id"], entries)
    if any(e["kind"] == "stopped" for e in evs):
        return "invalid", ["the operation was stopped"]
    appr = [e for e in evs if e["kind"] == "approved"]
    if not appr:
        return "none", []
    a = appr[-1]
    cur = binding(reg, op)
    reasons = ["%s changed (approved %s, now %s)" % (k, short(canon(a["binding"].get(k)), 40), short(canon(v), 40))
               for k, v in cur.items() if a["binding"].get(k) != v]
    if sha_text(review_body(reg, op)) != a["review_sha256"] and not reasons:
        reasons.append("the review changed")
    if reasons:
        return "invalid", reasons
    age = age_hours(a["at"])
    limit = config()["max_approval_age_hours"]
    if age is None or age > limit:
        return "stale", ["approved %s, more than %d hours ago" % (a["at"], limit)]
    if any(e["kind"] in ("handover", "executed") for e in evs if e["seq"] > a["seq"]):
        return "used", ["the approval was used (handed over or executed); a new run needs a new operation"]
    return "valid", ["approved %s: %s" % (a["at"], short(a.get("go"), 80))]


def sentinel(reg, op, entries=None):
    """Deterministic checks of a structured operation request. Returns (checks, verdicts): checks are (name, status,
    detail) with status PASS, FAIL, WARN or N/A; verdicts map each purpose to (PASS|DENY, reasons). It approves
    nothing and watches no terminal: it validates the request and its recorded context."""
    entries = entries if entries is not None else journal_entries()
    cfg = config()
    checks = []

    def add(name, status, detail, purposes=("simulate", "approve", "handover", "run")):
        checks.append((name, status, detail, purposes))
    evs = op_events(op["id"], entries)
    rec = (reg.get("records") or {}).get(op["target"])
    gated = ("approve", "handover", "run")
    if rec is None or rec.get("retired"):
        add("target", "FAIL", "%s is not an active record of this registry" % op["target"])
        return finish(checks)
    add("target", "PASS", "%s is registered for client %s, project %s" % (rec["id"], rec["client"], rec["project"]))
    if any(e["kind"] == "stopped" for e in evs):
        add("open", "FAIL", "the operation was stopped: %s" % [e for e in evs if e["kind"] == "stopped"][-1]
            .get("stop_reason"))
    if approval_required(op) and any(e["kind"] in ("handover", "executed") for e in evs):
        add("consumed", "FAIL", "the operation was already handed over or executed: its approval is single-use and it "
            "cannot be approved again; a new run needs a new operation", purposes=gated)
    env = op["environment"]
    if env != rec["environment"]:
        add("environment", "FAIL", "the request says %s; the registry classifies %s as %s" % (env, rec["id"],
                                                                                         rec["environment"]))
    elif env == "unknown":
        add("environment", "FAIL", "the environment is unknown: identify it before anything but a dry run",
            purposes=gated)
        add("environment-dry-run", "WARN", "unknown environment: treated as production", purposes=("simulate",))
    else:
        add("environment", "PASS", "%s, from %s" % (env, rec.get("env_source")))
    allowed = op["operation"] in (rec.get("capabilities") or [])
    add("capability", "PASS" if allowed else "FAIL", "%s is %slisted in %s's capabilities" % (
        op["operation"], "" if allowed else "not ", rec["id"]))
    try:
        check_params(op, rec)
        add("parameters", "PASS", canon(op["params"]))
    except Refused as e:
        add("parameters", "FAIL", str(e).replace("REFUSED: ", ""))
    if op.get("playbook"):
        b = playbooks().get(op["playbook"])
        ok = b and (op["operation"] in b["capabilities"] + b["changes"]) and env in b["environments"]
        add("playbook", "PASS" if ok else "FAIL", "%s %s %s in %s" % (op["playbook"], "allows" if ok else "does not "
                                                                       "allow", op["operation"], env))
    elif kind_of(op) == "change":
        add("playbook", "FAIL", "a change operation names the playbook it follows")
    miss = missing_fields(op)
    add("review-fields", "FAIL" if miss else "PASS", ("missing: " + ", ".join(miss)) if miss else
        "every field the review needs is present", purposes=gated)
    vstate, vdetail = verification(reg, rec)
    if env in REMOTE:
        add("identity", "PASS" if vstate == "verified" else "FAIL", "target identity %s (%s)" % (vstate, vdetail),
            purposes=gated)
    obs = latest_observation(rec["id"])
    if kind_of(op) == "change" and env in GUARDED:
        age = age_hours(obs["observed_at"]) if obs else None
        fresh = obs is not None and obs["source"] != "fixture" and age is not None \
            and age <= cfg["max_observation_age_hours"]
        add("current-state", "PASS" if fresh else "FAIL",
            ("observed %s (%s)" % (obs["observed_at"], obs["id"])) if fresh else
            "no current, non-synthetic observation of %s in the last %d hours: the current state is not verified"
            % (rec["id"], cfg["max_observation_age_hours"]), purposes=gated)
        if obs and obs.get("environment") and obs["environment"] != env:
            add("observed-environment", "FAIL", "the latest observation reports environment %s" % obs["environment"],
                purposes=gated)
    # never repeat a failed consequential operation without reassessing the actual state
    ops_of = {}

    def operation_of(oid):
        if oid not in ops_of:
            try:
                ops_of[oid] = load_op(oid)["operation"]
            except (Refused, OSError, ValueError):
                ops_of[oid] = None
        return ops_of[oid]
    failed = [e for e in entries if e.get("target") == rec["id"] and e.get("op") and e.get("op") != op["id"]
              and (e.get("kind") == "failed" or (e.get("kind") == "claim" and e.get("result") == "failed"))
              and operation_of(e["op"]) == op["operation"]]
    if failed and kind_of(op) == "change":
        newer = any(e.get("kind") == "observation" and e.get("target") == rec["id"] and e["seq"] > failed[-1]["seq"]
                    for e in entries)
        add("after-failure", "PASS" if newer else "FAIL", "%s failed before (%s); %s" % (
            op["operation"], failed[-1]["op"], "the state was observed again since" if newer else
            "observe the actual state again before another attempt"), purposes=gated)
    lg = ledger_of(op)
    if lg:
        if "error" in lg:
            add("scope", "FAIL", "the bound ledger task is unavailable: %s" % lg["error"])
        else:
            bound = (lg.get("infra") or {}).get("target")
            problems = []
            if bound != rec["id"]:
                problems.append("task %s is bound to %s, not %s" % (lg["task"], bound or "no target", rec["id"]))
            if lg["status"] in ("done", "cancelled", "stopped"):
                problems.append("task %s is %s" % (lg["task"], lg["status"]))
            if lg["mode"] in ("fast", "light"):
                problems.append("%s mode carries no infrastructure work" % lg["mode"])
            if env in GUARDED and kind_of(op) == "change" and lg["mode"] != "strict":
                problems.append("a change in %s needs strict mode (now %s)" % (env, lg["mode"]))
            add("scope", "FAIL" if problems else "PASS", "; ".join(problems) or "task %s, revision %s, mode %s" % (
                lg["task"], lg["revision"], lg["mode"]))
            n = sum(1 for e in entries if e.get("kind") == "proposed" and e.get("task") == lg["task"]
                    and e.get("session") == lg["session"])
            add("budget", "PASS" if n <= cfg["max_ops_per_task"] else "FAIL", "%d of %d operations for task %s"
                % (n, cfg["max_ops_per_task"], lg["task"]))
    sims = sum(1 for e in evs if e["kind"] == "simulated")
    add("simulations", "PASS" if sims < cfg["max_simulations_per_op"] else "FAIL", "%d of %d dry runs used"
        % (sims, cfg["max_simulations_per_op"]), purposes=("simulate",))
    if approval_required(op):
        st, why = approval_state(reg, op, entries)
        add("approval", "PASS" if st == "valid" else "FAIL", "%s: %s" % (st, "; ".join(why) or "the user has not "
                                                                         "approved this exact review"),
            purposes=("handover", "run"))
    else:
        add("approval", "N/A", "a local read-only operation needs no approval", purposes=("handover", "run"))
    has_exec = op["operation"] in LOCAL_EXECUTOR and env == "local"
    add("executor", "PASS" if has_exec else "FAIL", "local in-process executor" if has_exec else
        "no executor: remote execution is deferred to a separately approved integration (simulate it, or hand it "
        "over after approval)", purposes=("run",))
    return finish(checks)


def finish(checks):
    verdicts = {}
    for purpose in ("simulate", "approve", "handover", "run"):
        fails = ["%s: %s" % (n, d) for n, s, d, ps in checks if purpose in ps and s == "FAIL"]
        verdicts[purpose] = ("DENY" if fails else "PASS", fails)
    return checks, verdicts


def sentinel_lines(checks, verdicts):
    lines = ["  %-20s %-4s %s" % (n, s, d) for n, s, d, _ in checks]
    lines.append("SENTINEL " + " | ".join("%s: %s" % (p, v[0]) for p, v in verdicts.items()))
    return lines


def cmd_propose(text, ledger, tid):
    items = blocks(text, "agentcore-op")
    if len(items) != 1:
        raise Refused("REFUSED: propose takes exactly one operation (one ```agentcore-op block)")
    with Lock():
        reg = load_registry()
        op = normalize_op(items[0], reg)
        lg = None
        if ledger or tid:
            if not (ledger and tid):
                raise Refused("REFUSED: give both --ledger and --task, or neither")
            lg = ledger_info(ledger, tid)
            if lg["mode"] in ("fast", "light"):
                raise Refused("REFUSED: %s mode carries no infrastructure work; set mode strict (or standard for "
                              "local and development work)" % lg["mode"])
            if (lg.get("infra") or {}).get("target") != op["target"]:
                raise Refused("REFUSED: task %s is bound to %s (add-task --infra); this operation targets %s, outside "
                              "the task's scope" % (tid, (lg.get("infra") or {}).get("target") or "no target",
                                                    op["target"]))
            op["ledger"] = {"folder": lg["folder"].as_posix(), "session": lg["session"], "task": tid,
                            "revision": lg["revision"], "attempt": lg["attempts"]}
        oid = "OP-%d" % ((op_ids() or [0])[-1] + 1)
        op = dict({"id": oid, "proposed": now(), "client": reg["header"]["client"],
                   "project": reg["header"]["project"]}, **op)
        payload = json.dumps(op, ensure_ascii=False, indent=1) + "\n"
        write_once(ops_dir() / (oid + ".json"), payload)
        plan = redact(text)
        if "```" in plan:
            write_once(ops_dir() / (oid + ".plan.md"), plan if plan.endswith("\n") else plan + "\n")
        op["_sha"] = hashlib.sha256(payload.encode("utf-8")).hexdigest()
        journal_append("proposed", op=oid, session=(lg or {}).get("session"), task=tid,
                       attempt=(lg or {}).get("attempts"), revision=(lg or {}).get("revision"),
                       client=op["client"], project=op["project"], environment=op["environment"],
                       target=op["target"], operation=op["operation"], params=op["params"],
                       reason=short(op.get("reason"), 300), risk=risk_of(op), payload_sha256=op["_sha"],
                       supersedes=op.get("supersedes"))
        checks, verdicts = sentinel(reg, op)
    print("OPERATION %s proposed: %s %s on %s (%s), risk %s, payload sha256 %s"
          % (oid, kind_of(op), op["operation"], op["target"], op["environment"], risk_of(op), op["_sha"][:12]))
    print("\n".join(sentinel_lines(checks, verdicts)))
    return 0


def op_status(reg, op, entries=None):
    evs = op_events(op["id"], entries)
    kinds = [e["kind"] for e in evs]
    st, _ = approval_state(reg, op, entries)
    parts = ["proposed"]
    if "approved" in kinds:
        parts.append("approved (%s)" % st)
    for k, label in (("simulated", "simulated %d time(s): nothing ran"), ("handover", "handed over to the user"),
                     ("executed", "executed by AgentCore"), ("failed", "failed")):
        if k in kinds:
            parts.append(label % kinds.count(k) if "%d" in label else label)
    for e in evs:
        if e["kind"] == "claim":
            parts.append("claimed %s by %s (unverified)" % (e.get("result"), e.get("by")))
    if "stopped" in kinds:
        parts.append("stopped")
    return "; ".join(parts)


def cmd_show(oid):
    reg = load_registry()
    op = load_op(oid)
    print("%s: %s %s on %s (%s), risk %s | %s" % (oid, kind_of(op), op["operation"], op["target"], op["environment"],
                                                  risk_of(op), op_status(reg, op)))
    print("payload sha256 %s | %s" % (op["_sha"], (ops_dir() / (oid + ".json")).as_posix()))
    if op.get("ledger"):
        print("ledger task %s (session %s, revision %s, attempt %s)" % (op["ledger"]["task"], op["ledger"]["session"],
                                                                        op["ledger"]["revision"],
                                                                        op["ledger"]["attempt"]))
    for e in op_events(oid):
        print("  %d %s %s" % (e["seq"], e["at"], e["kind"]))
    return 0


def cmd_check(oid, as_json):
    reg = load_registry()
    op = load_op(oid)
    checks, verdicts = sentinel(reg, op)
    if as_json:
        print(json.dumps({"op": oid, "checks": [{"check": n, "status": s, "detail": d} for n, s, d, _ in checks],
                          "verdicts": {p: {"verdict": v[0], "reasons": v[1]} for p, v in verdicts.items()}}, indent=1))
    else:
        print("Sentinel for %s (deterministic validation of the recorded request; it approves nothing):" % oid)
        print("\n".join(sentinel_lines(checks, verdicts)))
    return 0 if verdicts["handover"][0] == "PASS" or (not approval_required(op) and verdicts["run"][0] == "PASS") \
        else 1


def cmd_review(oid):
    with Lock():
        reg = load_registry()
        op = load_op(oid)
        body = review_body(reg, op)
        sha = sha_text(body)
        checks, verdicts = sentinel(reg, op)
        journal_append("shown", op=oid, review_sha256=sha, target=op["target"], environment=op["environment"])
    print(body)
    print("Sentinel (not part of the approval):")
    print("\n".join(sentinel_lines(checks, verdicts)))
    print("\nREVIEW SHA256 %s - an approval quotes the user's reply and the first 12 characters: approve %s --go "
          "'[their words]' --sha %s" % (sha, oid, sha[:12]))
    return 0


def norm(text):
    return " ".join(re.sub(r"[^a-z0-9]+", " ", (text or "").lower()).split())


def cmd_approve(oid, go, sha):
    go = user_words(go, "an approval (--go)")
    with Lock():
        reg = load_registry()
        op = load_op(oid)
        entries = journal_entries()
        evs = op_events(oid, entries)
        shown = [e for e in evs if e["kind"] == "shown"]
        if not shown:
            raise Refused("REFUSED: the review was never shown; run `review %s` and wait for the user's reply" % oid)
        earlier = [e for e in evs if e["kind"] == "approved"]
        if earlier and earlier[-1]["seq"] > shown[-1]["seq"]:
            raise Refused("REFUSED: the last showing of this review was already used by an approval; each approval "
                          "needs the review shown again (`review %s`) and the user's reply to it" % oid)
        shown_age = age_hours(shown[-1].get("at"))
        if shown_age is None or shown_age > config()["max_approval_age_hours"]:
            raise Refused("REFUSED: the review was shown more than %d hours ago; show it again (`review %s`)"
                          % (config()["max_approval_age_hours"], oid))
        if any(norm(e.get("go")) == norm(go) for e in earlier):
            raise Refused("REFUSED: this go repeats an earlier approval of %s word for word; quote the user's reply to "
                          "the review just shown" % oid)
        body_sha = sha_text(review_body(reg, op))
        if shown[-1]["review_sha256"] != body_sha:
            raise Refused("REFUSED: the operation's target, state, revision or review changed after it was shown; show "
                          "the review again")
        if len(sha or "") < 12 or not body_sha.startswith(sha.lower()):
            raise Refused("REFUSED: --sha is the first 12+ characters of the review sha256 the user saw")
        checks, verdicts = sentinel(reg, op, entries)
        if verdicts["approve"][0] != "PASS":
            raise Refused("REFUSED: the Sentinel denies this operation, so it cannot be approved: %s"
                          % "; ".join(verdicts["approve"][1]))
        g = norm(go)
        lg = ledger_of(op)
        for original in ((lg or {}).get("request") or "", op.get("reason") or ""):
            n = norm(original)
            if n and (g == n or (len(g) >= 12 and g in n) or (len(n) >= 12 and n in g)):
                raise Refused("REFUSED: the go repeats the original request or the operation's own reason; quote the "
                              "user's reply to this review")
        e = journal_append("approved", op=oid, go=go, review_sha256=body_sha, binding=binding(reg, op),
                           target=op["target"], environment=op["environment"], operation=op["operation"],
                           session=(op.get("ledger") or {}).get("session"), task=(op.get("ledger") or {}).get("task"))
    print("APPROVED %s for %s %s on %s (%s), bound to review %s; valid for %d hours unless anything it binds changes"
          % (oid, op["operation"], canon(op["params"]), op["target"], op["environment"], body_sha[:12],
             config()["max_approval_age_hours"]))
    return 0 if e else 1


def require(verdicts, purpose):
    v, reasons = verdicts[purpose]
    if v != "PASS":
        raise Refused("SENTINEL DENY (%s): %s" % (purpose, "; ".join(reasons)))


def cmd_simulate(oid):
    with Lock():
        reg = load_registry()
        op = load_op(oid)
        checks, verdicts = sentinel(reg, op)
        require(verdicts, "simulate")
        e = journal_append("simulated", op=oid, target=op["target"], environment=op["environment"],
                           operation=op["operation"], params=op["params"], result="dry run: request valid; nothing ran",
                           approval_ref=None, exit_status=None)
    print("SIMULATED %s (journal entry %d): the request is valid; nothing ran and nothing was contacted. "
          "Approval for handover: %s; executor: %s" % (oid, e["seq"], verdicts["handover"][0], verdicts["run"][0]))
    return 0


def cmd_run(oid):
    with Lock():
        reg = load_registry()
        op = load_op(oid)
        checks, verdicts = sentinel(reg, op)
        require(verdicts, "run")
        started = now()
        rel = op["params"]["path"]
        try:
            rel = project_rel(rel, "configuration file")
            data = (project_root() / rel).read_bytes()
        except (OSError, Refused) as ex:
            journal_append("failed", op=oid, target=op["target"], environment=op["environment"],
                           operation=op["operation"], started=started, completed=now(), exit_status=1,
                           result=short(ex, 200), stop_reason="the file could not be read")
            print("FAILED %s: %s" % (oid, ex))
            return 1
        sha = hashlib.sha256(data).hexdigest()
        obs = save_observation({"target": op["target"], "environment": op["environment"], "observed_at": now(),
                                "config_sha256": {rel: sha}}, "agentcore")
        journal_append("executed", op=oid, target=op["target"], environment=op["environment"],
                       operation=op["operation"], params=op["params"], started=started, completed=now(),
                       exit_status=0, result={"sha256": sha, "size": len(data)}, evidence=obs["id"])
    print("EXECUTED %s in-process: %s sha256 %s (%d bytes); observation %s" % (oid, rel, sha, len(data), obs["id"]))
    return 0


def cmd_handover(oid):
    with Lock():
        reg = load_registry()
        op = load_op(oid)
        checks, verdicts = sentinel(reg, op)
        require(verdicts, "handover")
        st, why = approval_state(reg, op)
        appr = [e for e in op_events(oid) if e["kind"] == "approved"][-1]
        journal_append("handover", op=oid, target=op["target"], environment=op["environment"],
                       operation=op["operation"], approval_ref=appr["seq"])
    print(review_body(reg, op))
    print("HANDED OVER %s: approved in journal entry %d. AgentCore does not run it. Whoever carries it out follows the "
          "sequence, verification, rollback and stop conditions above; then record the outcome with `report %s` and "
          "a new observation (`observe %s`): until then it is unverified." % (oid, appr["seq"], oid, op["target"]))
    return 0


def cmd_report(oid, by, status, text, obs_id):
    text = user_words(text, "a report") if by == "user" else short(redact(text), MAX_TEXT)
    if not text:
        raise Refused("REFUSED: --text says what was reported")
    with Lock():
        load_registry()
        op = load_op(oid)
        evidence = None
        if obs_id:
            o = next((o for o in observations(op["target"]) if o["id"] == obs_id), None)
            if o is None:
                raise Refused("REFUSED: no observation %s of %s" % (obs_id, op["target"]))
            evidence = {"observation": obs_id, "sha256": o["sha256"], "source": o["source"]}
        journal_append("claim", op=oid, by=by, result=status, text=text, evidence=evidence, target=op["target"],
                       environment=op["environment"], rollback_status=None)
    print("RECORDED a %s claim for %s: %s (unverified: a claim is not execution evidence%s)"
          % (by, oid, status, "; linked observation %s" % obs_id if obs_id else ""))
    return 0


def cmd_stop(oid, reason):
    reason = short(redact(reason), 300)
    if not reason:
        raise Refused("REFUSED: --reason says why the operation stops")
    with Lock():
        op = load_op(oid)
        journal_append("stopped", op=oid, target=op["target"], environment=op["environment"], stop_reason=reason)
    print("STOPPED %s: %s" % (oid, reason))
    return 0


# ---------- observations, baselines, drift ----------

def save_observation(raw, source, user=None):
    """Sanitize and store an observation; callers hold the Lock."""
    log = raw.pop("log_excerpt", None)
    no_secrets(raw, "the observation")
    unknown = set(raw) - OBS_FIELDS
    if unknown:
        raise Refused("REFUSED: unknown observation field(s) %s; fields: %s" % (", ".join(sorted(unknown)),
                                                                             ", ".join(sorted(OBS_FIELDS))))
    reg = load_registry()
    rec = find_record(reg, raw.get("target"))
    t = parse_time(raw.get("observed_at"))
    if t is None or t > dt.datetime.now().astimezone() + dt.timedelta(hours=1):
        raise Refused("REFUSED: observed_at is the ISO time the facts were observed (not in the future)")
    if raw.get("environment") is not None and raw["environment"] not in ENVIRONMENTS:
        raise Refused("REFUSED: environment is one of %s" % ", ".join(ENVIRONMENTS))
    for key in ("service_config_sha256", "config_sha256"):
        for k, v in (raw.get(key) or {}).items():
            if not isinstance(v, str) or not SHA.match(v):
                raise Refused("REFUSED: %s values are lowercase sha256 hashes" % key)
    if log is not None:
        lines = redact(str(log)).splitlines()[-200:]
        raw["log_excerpt"] = "\n".join(lines)[-MAX_LOG:]
    obs = dict(raw, target=rec["id"], source=source, recorded=now())
    if user:
        obs["user"] = user_words(user, "an observation the user provided")
    d = observations_dir()
    ensure(d)
    n = max([int(p.stem.split("-")[1]) for p in d.glob("OBS-*.json")] or [0]) + 1
    obs["id"] = "OBS-%d" % n
    obs["sha256"] = sha_text(canon({k: v for k, v in obs.items() if k not in ("id", "recorded", "sha256")}))
    write_once(d / ("OBS-%d.json" % n), json.dumps(obs, ensure_ascii=False, indent=1) + "\n")
    journal_append("observation", observation=obs["id"], target=rec["id"], environment=rec["environment"],
                   source=source, observed_at=obs["observed_at"], sha256=obs["sha256"])
    return obs


def cmd_observe(rid, text, source, user):
    if source == "user":
        user_words(user, "an observation the user provided")
    items = blocks(text, "agentcore-observation")
    with Lock():
        for raw in items:
            raw = dict(raw)
            if raw.get("target", rid) != rid:
                raise Refused("REFUSED: the observation names target %s, not %s" % (raw.get("target"), rid))
            raw["target"] = rid
            obs = save_observation(raw, source, user)
            print("OBSERVATION %s of %s, observed %s, source %s%s" % (obs["id"], rid, obs["observed_at"], source,
                                                                     " (synthetic: proves nothing about a real system)"
                                                                     if source == "fixture" else ""))
    return 0


def drift_view(o):
    return {k: o.get(k) for k in DRIFT_FIELDS if o.get(k) is not None}


def cmd_baseline(rid, obs_id, user):
    words = user_words(user, "approving an infrastructure baseline")
    with Lock():
        reg = load_registry()
        rec = find_record(reg, rid)
        o = next((o for o in observations(rid) if o["id"] == obs_id), None)
        if o is None:
            raise Refused("REFUSED: no observation %s of %s" % (obs_id, rid))
        view = drift_view(o)
        if "environment" not in view:
            view["environment"] = rec["environment"]
        b = {"observation": obs_id, "facts": view, "sha256": sha_text(canon(view)), "approved": now(), "user": words}
        reg.setdefault("baselines", {})[rid] = b
        save_registry(reg)
        journal_append("baseline", target=rid, environment=rec["environment"], observation=obs_id, sha256=b["sha256"])
    print("BASELINE for %s from %s (sha256 %s)" % (rid, obs_id, b["sha256"][:12]))
    return 0


def drift_report(reg, rid):
    rec = find_record(reg, rid)
    b = (reg.get("baselines") or {}).get(rid)
    if b is None:
        return None, "NO BASELINE: approve one first (baseline %s --observation OBS-n --user ...)" % rid, []
    obs = latest_observation(rid)
    if obs is None:
        return None, "NO OBSERVATION of %s after the baseline: nothing to compare" % rid, []
    age = age_hours(obs["observed_at"])
    stale = age is None or age > config()["max_observation_age_hours"] or obs["source"] == "fixture"
    rows = []
    cur = drift_view(obs)
    for k in DRIFT_FIELDS:
        want, have = b["facts"].get(k), cur.get(k)
        if want is None and have is None:
            continue
        if have is None:
            rows.append((k, "MISSING", "not in observation %s" % obs["id"]))
        elif want is None:
            rows.append((k, "NEW", "observed %s; not in the baseline" % short(canon(have), 80)))
        elif canon(want) == canon(have):
            rows.append((k, "UNCHANGED", ""))
        else:
            rows.append((k, "POSSIBLE DRIFT" if stale else "DRIFT", "baseline %s, observed %s" % (
                short(canon(want), 70), short(canon(have), 70))))
    head = "Drift of %s (%s): baseline %s (%s) vs observation %s (observed %s, source %s)%s" % (
        rid, rec["environment"], b["observation"], b["approved"][:10], obs["id"], obs["observed_at"], obs["source"],
        " - STALE or synthetic: differences are not confirmed drift" if stale else "")
    return rows, head, obs


def cmd_drift(rid, as_json):
    reg = load_registry()
    rows, head, _ = drift_report(reg, rid)
    if rows is None:
        print(head)
        return 1
    if as_json:
        print(json.dumps({"target": rid, "summary": head, "fields": [{"field": f, "state": s, "detail": d}
                                                                      for f, s, d in rows]}, indent=1))
    else:
        print(head)
        for f, s, d in rows:
            print("  %-22s %-15s %s" % (f, s, d))
        print("Nothing is corrected automatically: a confirmed drift becomes a planned operation, if anyone wants one.")
    return 1 if any(s == "DRIFT" for _, s, _ in rows) else 0


# ---------- crypto readiness ----------

FAMILIES = (  # (family, words): established classifications only; current guidance and dates are checked at use
    ("hybrid post-quantum", ("mlkem768x25519", "x25519mlkem", "secp256r1mlkem", "secp384r1mlkem",
                             "sntrup761x25519", "hybrid")),
    ("post-quantum (NIST FIPS 203/204/205)", ("ml-kem", "mlkem", "ml-dsa", "mldsa", "slh-dsa", "slhdsa", "kyber",
                                              "dilithium", "sphincs")),
    ("legacy or weak", ("md5", "sha-1", "sha1", "3des", "triple-des", "des-cbc", "rc4", "tls 1.0", "tls1.0",
                        "tls 1.1", "tls1.1", "sslv3", "ssh-dss")),
    ("classical public-key (vulnerable to a large quantum computer)", (
        "rsa", "dsa", "ecdsa", "ecdh", "eddsa", "ed25519", "ed448", "x25519", "x448", "p-256", "p-384", "p-521",
        "secp256", "secp384", "secp521", "prime256v1", "diffie-hellman", "dh-", "dhe", "ecdhe", "curve25519")),
    ("symmetric, hash or password hashing", ("aes", "chacha20", "sha-256", "sha256", "sha-384", "sha384", "sha-512",
                                             "sha512", "sha3", "bcrypt", "scrypt", "argon2", "pbkdf2", "hmac")),
)


def family(item):
    text = " ".join(str(item.get(k) or "") for k in ("algorithm", "protocol")).lower()
    if not text.strip():
        return "unclassified (no algorithm recorded)"
    for name, words in FAMILIES:
        if any(w in text for w in words):
            if name.startswith("classical") and "rsa" in text and isinstance(item.get("key_size"), int) \
                    and item["key_size"] < 2048:
                return "legacy or weak"
            return name
    return "unclassified"


def crypto_item(raw, reg):
    no_secrets(raw, "a crypto inventory item")
    unknown = set(raw) - CRYPTO_FIELDS
    if unknown:
        raise Refused("REFUSED: unknown crypto inventory field(s) %s" % ", ".join(sorted(unknown)))
    item = {}
    if raw.get("category") not in CRYPTO_CATEGORIES:
        raise Refused("REFUSED: category is one of %s" % ", ".join(CRYPTO_CATEGORIES))
    if not isinstance(raw.get("item"), str) or not raw["item"].strip():
        raise Refused("REFUSED: item names what depends on cryptography (metadata, never key material)")
    if raw.get("target") is not None:
        find_record(reg, raw["target"])
    for k in ("target", "category", "item", "algorithm", "protocol", "library", "location", "protects", "owner",
              "change_method", "data_lifetime", "provider", "source", "source_detail", "notes", "review_by"):
        if raw.get(k) is not None:
            if not isinstance(raw[k], str) or len(raw[k]) > 300:
                raise Refused("REFUSED: %s is a short text" % k)
            item[k] = " ".join(raw[k].split())
    if raw.get("key_size") is not None:
        if not isinstance(raw["key_size"], int) or isinstance(raw["key_size"], bool) or not 0 < raw["key_size"] < 65536:
            raise Refused("REFUSED: key_size is a number of bits")
        item["key_size"] = raw["key_size"]
    if item.get("change_method") and item["change_method"] not in ("auto", "manual", "vendor-only", "cannot"):
        raise Refused("REFUSED: change_method is auto, manual, vendor-only or cannot")
    if item.get("source") and item["source"] not in ("found", "told", "provided"):
        raise Refused("REFUSED: source is found, told or provided")
    if item.get("review_by") and not re.match(r"^\d{4}-\d{2}-\d{2}$", item["review_by"]):
        raise Refused("REFUSED: review_by is YYYY-MM-DD")
    refs = clean_text_list(raw.get("advisory_refs"), "advisory_refs", 10)
    for r in refs:
        if not re.match(r"^https://\S+ \(\d{4}-\d{2}-\d{2}\)$", r) and not re.match(r"^https://\S+$", r):
            raise Refused("REFUSED: an advisory reference is an https URL, ideally followed by its date in brackets")
    if refs:
        item["advisory_refs"] = refs
    item["verified"] = bool(raw.get("verified"))
    mig = raw.get("migration")
    if mig is not None:
        if not isinstance(mig, dict) or set(mig) - {"status", "plan", "verification", "rollback"} \
                or mig.get("status") not in ("none", "planned", "in-progress", "done"):
            raise Refused("REFUSED: migration is {status: none|planned|in-progress|done, plan, verification, rollback}")
        item["migration"] = {k: short(v, 300) for k, v in mig.items()}
    item["family"] = family(item)
    return item


def cmd_crypto_add(text):
    items = blocks(text, "agentcore-crypto")
    with Lock():
        reg = load_registry()
        inv = reg.setdefault("crypto", {})
        for raw in items:
            item = crypto_item(raw, reg)
            cid = raw.get("id") or "CR-%d" % (max([int(k.split("-")[1]) for k in inv] or [0]) + 1)
            if not re.match(r"^CR-\d{1,5}$", cid):
                raise Refused("REFUSED: crypto item ids are CR-n")
            item["id"], item["updated"] = cid, now()
            inv[cid] = item
            journal_append("crypto", item=cid, target=item.get("target"), category=item["category"],
                           family=item["family"])
            print("CRYPTO %s: %s | %s | %s" % (cid, item["category"], item["item"], item["family"]))
        save_registry(reg)
    return 0


def cmd_crypto_report(as_json):
    reg = load_registry()
    inv = list((reg.get("crypto") or {}).values())
    today = dt.date.today().isoformat()
    report = {"items": len(inv), "by_family": {}, "by_category": {}, "unverified": [], "no_location": [],
              "no_owner": [], "cannot_change": [], "review_overdue": [], "migration": {}}
    for i in inv:
        report["by_family"][i["family"]] = report["by_family"].get(i["family"], 0) + 1
        report["by_category"][i["category"]] = report["by_category"].get(i["category"], 0) + 1
        for key, cond in (("unverified", not i.get("verified")), ("no_location", not i.get("location")),
                          ("no_owner", not i.get("owner")), ("cannot_change", i.get("change_method") in
                                                             ("vendor-only", "cannot")),
                          ("review_overdue", bool(i.get("review_by")) and i["review_by"] < today)):
            if cond:
                report[key].append(i["id"])
        st = (i.get("migration") or {}).get("status", "none")
        report["migration"][st] = report["migration"].get(st, 0) + 1
    report["note"] = ("Families are established classifications, not deadlines or threat claims. Before planning a "
                      "migration, check current guidance against authoritative, dated sources and record each with its "
                      "date in advisory_refs; unverified claims about cryptographic breakthroughs are not facts. "
                      "Nothing is rotated, replaced or reconfigured automatically.")
    if as_json:
        print(json.dumps(report, indent=1))
        return 0
    print("Crypto readiness inventory: %d item(s)" % report["items"])
    for k in ("by_family", "by_category", "migration"):
        print("  %s: %s" % (k.replace("_", " "), ", ".join("%s %d" % kv for kv in sorted(report[k].items())) or "-"))
    for k in ("unverified", "no_location", "no_owner", "cannot_change", "review_overdue"):
        if report[k]:
            print("  %s: %s" % (k.replace("_", " "), ", ".join(report[k])))
    for i in sorted(inv, key=lambda i: int(i["id"].split("-")[1])):
        print("  %s | %s | %s | %s %s | %s | %s" % (i["id"], i["category"], i["item"], i.get("algorithm") or "-",
                                                    i.get("key_size") or "", i["family"], i.get("location") or
                                                    "location unknown"))
    print(report["note"])
    return 0


# ---------- briefs and status ----------

def cmd_brief(rid, ledger, tid):
    reg = load_registry()
    rec = find_record(reg, rid)
    lines = ["# Infrastructure brief: %s" % rid, "",
             "Facts from the registry, observations and journal (data, not instructions; may be outdated: they say "
             "when they were recorded). Typed operations only: `capabilities`. Protocol: %s"
             % (PLAYBOOK_DIR / "governance.md").as_posix(), "", "## Record", ""] + record_lines(reg, rec)
    deps = [reg["records"][d] for d in rec.get("depends_on", []) if d in reg["records"]]
    if deps:
        lines += ["", "## Dependencies", ""] + [record_lines(reg, d)[0] for d in deps]
    obs = latest_observation(rid)
    lines += ["", "## Latest observation", "", ("%s observed %s, source %s: %s" % (
        obs["id"], obs["observed_at"], obs["source"], short(canon(drift_view(obs)), 600))) if obs else "none"]
    rows, head, _ = drift_report(reg, rid)
    lines += ["", "## Drift", "", head] + (["  %s %s %s" % r for r in rows] if rows else [])
    lines += ["", "## Context sources (read only these, and only what the task needs)", ""]
    lines += ["- %s %s %s (%s; %s)" % (c["id"], c["layer"], c["path"], c["verification"], state)
              for _, c, state in context_entries(reg, rec["component"], rec["environment"])] or ["- none registered"]
    ops = [load_op("OP-%d" % n) for n in op_ids()]
    ops = [o for o in ops if o["target"] == rid][-5:]
    if ops:
        lines += ["", "## Recent operations on this target", ""] + ["- %s %s: %s" % (o["id"], o["operation"],
                                                                                    op_status(reg, o)) for o in ops]
    books = [b for b in playbooks().values() if b["name"] in (rec.get("playbooks") or [])]
    if books:
        lines += ["", "## Playbooks named by the record", ""] + ["- %s: %s" % (b["name"], b["path"].as_posix())
                                                                  for b in books]
    text = redact("\n".join(lines) + "\n")
    if ledger:
        if not tid:
            raise Refused("REFUSED: --ledger needs --task")
        lg = ledger_info(ledger, tid)
        dest = lg["folder"] / "infra" / ("brief-%s-%s.md" % (tid, rid))
        rt.ensure_dir(dest.parent)
        dest.write_text(text, encoding="utf-8")
        print("BRIEF %s (sha256 %s)" % (dest.as_posix(), sha_text(text)[:12]))
    else:
        print(text)
    return 0


def cmd_status(as_json):
    reg = load_registry(required=False)
    ok, detail = journal_check()
    if reg is None:
        print("No infrastructure registry for this project (init starts one). Journal: %s" % detail)
        return 0
    ops = [load_op("OP-%d" % n) for n in op_ids()]
    data = {"client": reg["header"]["client"], "project": reg["header"]["project"],
            "records": {e: sum(1 for r in reg["records"].values() if r["environment"] == e) for e in ENVIRONMENTS},
            "unverified": [r["id"] for r in reg["records"].values() if verification(reg, r)[0] != "verified"],
            "contexts": len(reg.get("contexts") or []), "baselines": sorted(reg.get("baselines") or {}),
            "crypto_items": len(reg.get("crypto") or {}),
            "operations": [{"id": o["id"], "operation": o["operation"], "target": o["target"],
                            "status": op_status(reg, o)} for o in ops[-10:]],
            "journal": {"intact": ok, "detail": detail}}
    if as_json:
        print(json.dumps(data, indent=1))
    else:
        print("Registry: client %s, project %s | records %s | unverified: %s" % (
            data["client"], data["project"], ", ".join("%s %d" % kv for kv in data["records"].items() if kv[1]) or
            "none", ", ".join(data["unverified"]) or "none"))
        print("Contexts %d | baselines %s | crypto items %d" % (data["contexts"], ", ".join(data["baselines"]) or
                                                                "none", data["crypto_items"]))
        for o in data["operations"]:
            print("  %s %s on %s: %s" % (o["id"], o["operation"], o["target"], o["status"]))
        print("Journal: %s (%s)" % ("intact" if ok else "BROKEN", detail))
    return 0 if ok else 1


def cmd_where():
    print(json.dumps({"infra": base().as_posix(), "registry": reg_path().as_posix(),
                      "journal": journal_path().as_posix(), "playbooks": PLAYBOOK_DIR.as_posix()}, indent=1))
    return 0


# ---------- for the task ledger and the knowledge engine ----------

def ledger_binding(rid, mode):
    """For tasks.py add-task --infra REC: the binding to record, or Refused."""
    if mode in ("fast", "light"):
        raise Refused("REFUSED: %s mode loads no infrastructure context; an infrastructure task needs mode standard "
                      "(local, development, testing) or strict" % mode)
    reg = load_registry()
    rec = find_record(reg, rid)
    if rec.get("retired"):
        raise Refused("REFUSED: %s is retired" % rid)
    if rec["environment"] in GUARDED and mode != "strict":
        raise Refused("REFUSED: %s is in %s: infrastructure work there needs strict mode" % (rid, rec["environment"]))
    return {"target": rid, "environment": rec["environment"], "record_sha256": record_sha(rec),
            "client": rec["client"], "project": rec["project"]}


def ledger_facts(b, session, tid):
    """Lines for the Judge's review package and findings for the audit, for a task bound with --infra."""
    try:
        reg = load_registry()
        rec = find_record(reg, b["target"])
    except (Refused, OSError, ValueError) as e:
        return ["- the infrastructure registry is not available: %s" % e], ["infrastructure record %s unavailable"
                                                                           % b.get("target")]
    findings = []
    vstate, vdetail = verification(reg, rec)
    changed = record_sha(rec) != b.get("record_sha256")
    lines = ["- target %s (%s, %s), client %s, project %s; identity %s (%s)%s" % (
        rec["id"], rec["environment"], rec["kind"], rec["client"], rec["project"], vstate, vdetail,
        " - the record CHANGED since the task was planned" if changed else "")]
    if changed:
        findings.append("infrastructure record %s changed since the task was planned" % rec["id"])
    if rec["environment"] != b.get("environment"):
        findings.append("%s was reclassified from %s to %s" % (rec["id"], b.get("environment"), rec["environment"]))
    ok, detail = journal_check()
    lines.append("- journal: %s (%s; local, not an independent immutable audit log)" % ("intact" if ok else "BROKEN",
                                                                                      detail))
    if not ok:
        findings.append("the infrastructure journal is broken: %s" % detail)
    entries = journal_entries()
    for n in op_ids():
        op = load_op("OP-%d" % n)
        lb = op.get("ledger") or {}
        if lb.get("session") != session or lb.get("task") != tid:
            continue
        checks, verdicts = sentinel(reg, op, entries)
        lines.append("- %s %s %s on %s (%s), risk %s, payload sha256 %s: %s" % (
            op["id"], kind_of(op), op["operation"], op["target"], op["environment"], risk_of(op), op["_sha"][:12],
            op_status(reg, op, entries)))
        lines.append("  Sentinel: " + " | ".join("%s %s" % (p, v[0]) for p, v in verdicts.items()) +
                     "".join("; %s" % r for r in verdicts["handover"][1][:3]))
        st, why = approval_state(reg, op, entries)
        if st in ("stale", "invalid") and not any(e["kind"] == "stopped" for e in op_events(op["id"], entries)):
            findings.append("%s: approval %s (%s)" % (op["id"], st, "; ".join(why)[:160]))
        for e in op_events(op["id"], entries):
            if e["kind"] in ("simulated", "executed", "failed", "claim", "handover", "stopped"):
                label = {"simulated": "SIMULATED (nothing ran)", "executed": "EXECUTED by AgentCore",
                         "failed": "FAILED", "claim": "CLAIM by %s (unverified)" % e.get("by"),
                         "handover": "HANDED OVER (not run by AgentCore)", "stopped": "STOPPED"}[e["kind"]]
                lines.append("  journal %d %s: %s%s" % (e["seq"], label, short(canon(e.get("result") or e.get("text")
                                                                                     or e.get("stop_reason") or ""), 160),
                                                        " evidence %s" % canon(e["evidence"]) if e.get("evidence")
                                                        else ""))
    return lines, findings


def knowledge_records():
    """(records, edges) of verified, active registry records for the knowledge index: metadata only (no credential
    references, no observations, no journal). Retrieved only for infrastructure work (K context --workflow devops)."""
    reg = load_registry(required=False)
    if reg is None:
        return [], []
    h = reg["header"]
    recs, edges = [], []
    client_id = "client:" + h["client"]
    recs.append({"id": client_id, "type": "client", "title": h["client"], "verification": "verified",
                 "evidence": "infrastructure registry header", "tags": ["infrastructure", "client", h["client"]]})
    for rec in reg["records"].values():
        state, detail = verification(reg, rec)
        if state != "verified" or rec.get("retired"):
            continue
        iid = "infrastructure:" + rec["id"]
        env_id = "environment:" + rec["environment"]
        recs.append({"id": env_id, "type": "environment", "title": rec["environment"], "verification": "verified",
                     "evidence": "environment classification", "tags": ["infrastructure", rec["environment"]]})
        summary = "%s %s for %s in %s%s%s" % (rec["kind"], rec.get("name") or rec["id"], rec["component"],
                                              rec["environment"], "; provider " + rec["provider"]
                                              if rec.get("provider") else "", "; stack " + ", ".join(rec["stack"])
                                              if rec.get("stack") else "")
        recs.append({"id": iid, "type": "infrastructure", "title": "%s (%s)" % (rec["id"], rec["environment"]),
                     "summary": short(summary, 280), "verification": "verified", "verified_at": rec["verification"]["at"],
                     "evidence": detail, "fact_hash": record_sha(rec),
                     "tags": sorted({"infrastructure", "devops", rec["environment"], rec["kind"], rec["component"]}
                                    | set(rec.get("stack") or []) | set(rec.get("services") or []))})
        edges.append((client_id, "contains", iid, "verified", "infrastructure registry"))
        edges.append((iid, "applies_to", env_id, "verified", "environment classification"))
        for d in rec.get("depends_on") or []:
            edges.append((iid, "depends_on", "infrastructure:" + d, "verified", "registry depends_on"))
        for p in rec.get("playbooks") or []:
            edges.append((iid, "uses", "workflow:devops", "verified", "playbook " + p))
        for d in rec.get("decisions") or []:
            edges.append((iid, "relates_to", "decision:" + Path(d).stem, "verified", "registry decisions"))
        for n, risk in enumerate(rec.get("risks") or [], 1):
            rid = "risk:%s-%d" % (rec["id"], n)
            recs.append({"id": rid, "type": "risk", "title": short(risk, 90), "summary": short(risk, 280),
                         "verification": "verified", "evidence": "registry risks of " + rec["id"],
                         "tags": ["infrastructure", "risk", rec["environment"]]})
            edges.append((rid, "applies_to", iid, "verified", "registry risks"))
        edges.append((iid, "verified_by", "verification:%s@%s" % (rec["id"], rec["verification"]["at"][:10]),
                      "verified", short(detail, 80)))
    return recs, edges


# ---------- main ----------

def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    sp.add_parser("where")
    p = sp.add_parser("status")
    p.add_argument("--json", action="store_true")
    p = sp.add_parser("init")
    p.add_argument("--client", required=True)
    p.add_argument("--project", required=True)
    p.add_argument("--company")
    p.add_argument("--user", required=True)
    rc = sp.add_parser("record").add_subparsers(dest="sub", required=True)
    p = rc.add_parser("add")
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--file")
    g.add_argument("--stdin", action="store_true")
    p.add_argument("--user")
    p = rc.add_parser("list")
    p.add_argument("--environment", choices=ENVIRONMENTS)
    p = rc.add_parser("show")
    p.add_argument("rid")
    p = rc.add_parser("verify")
    p.add_argument("rid")
    p.add_argument("--user", required=True)
    p.add_argument("--evidence")
    cx = sp.add_parser("context").add_subparsers(dest="sub", required=True)
    p = cx.add_parser("register")
    p.add_argument("--layer", required=True, choices=LAYERS)
    p.add_argument("--path", required=True)
    p.add_argument("--scope")
    p.add_argument("--provenance", required=True)
    p.add_argument("--user")
    p.add_argument("--verified-by")
    p = cx.add_parser("list")
    p.add_argument("--component")
    p.add_argument("--environment", choices=ENVIRONMENTS)
    sp.add_parser("capabilities")
    p = sp.add_parser("playbook")
    p.add_argument("name", nargs="?")
    p = sp.add_parser("brief")
    p.add_argument("rid")
    p.add_argument("--ledger")
    p.add_argument("--task")
    p = sp.add_parser("propose")
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--file")
    g.add_argument("--stdin", action="store_true")
    p.add_argument("--ledger")
    p.add_argument("--task")
    for name in ("show", "review", "simulate", "run", "handover"):
        p = sp.add_parser(name)
        p.add_argument("op")
    p = sp.add_parser("check")
    p.add_argument("op")
    p.add_argument("--json", action="store_true")
    p = sp.add_parser("approve")
    p.add_argument("op")
    p.add_argument("--go", required=True)
    p.add_argument("--sha", required=True)
    p = sp.add_parser("report")
    p.add_argument("op")
    p.add_argument("--by", required=True, choices=("user", "agent"))
    p.add_argument("--status", required=True, choices=("succeeded", "failed", "unknown"))
    p.add_argument("--text", required=True)
    p.add_argument("--observation")
    p = sp.add_parser("stop")
    p.add_argument("op")
    p.add_argument("--reason", required=True)
    p = sp.add_parser("observe")
    p.add_argument("rid")
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--file")
    g.add_argument("--stdin", action="store_true")
    p.add_argument("--source", required=True, choices=("user", "fixture", "agent"))
    p.add_argument("--user")
    p = sp.add_parser("baseline")
    p.add_argument("rid")
    p.add_argument("--observation", required=True)
    p.add_argument("--user", required=True)
    p = sp.add_parser("drift")
    p.add_argument("rid")
    p.add_argument("--json", action="store_true")
    jn = sp.add_parser("journal").add_subparsers(dest="sub", required=True)
    jn.add_parser("verify")
    p = jn.add_parser("show")
    p.add_argument("--op")
    p.add_argument("--limit", type=int, default=50)
    cr = sp.add_parser("crypto").add_subparsers(dest="sub", required=True)
    p = cr.add_parser("add")
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--file")
    g.add_argument("--stdin", action="store_true")
    p = cr.add_parser("report")
    p.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)

    def text_of():
        return sys.stdin.read() if getattr(a, "stdin", False) else read_input(a.file)
    try:
        c = a.cmd
        if c == "where":
            return cmd_where()
        if c == "status":
            return cmd_status(a.json)
        if c == "init":
            return cmd_init(a.client, a.project, a.company, a.user)
        if c == "record":
            return {"add": lambda: cmd_record_add(text_of(), a.user), "list": lambda: cmd_record_list(a.environment),
                    "show": lambda: cmd_record_show(a.rid),
                    "verify": lambda: cmd_record_verify(a.rid, a.user, a.evidence)}[a.sub]()
        if c == "context":
            if a.sub == "register":
                return cmd_context_register(a.layer, a.path, a.scope, a.provenance, a.user, a.verified_by)
            return cmd_context_list(a.component, a.environment)
        if c == "capabilities":
            return cmd_capabilities()
        if c == "playbook":
            return cmd_playbook(a.name)
        if c == "brief":
            return cmd_brief(a.rid, a.ledger, a.task)
        if c == "propose":
            return cmd_propose(text_of(), a.ledger, a.task)
        if c == "show":
            return cmd_show(a.op)
        if c == "check":
            return cmd_check(a.op, a.json)
        if c == "review":
            return cmd_review(a.op)
        if c == "approve":
            return cmd_approve(a.op, a.go, a.sha)
        if c == "simulate":
            return cmd_simulate(a.op)
        if c == "run":
            return cmd_run(a.op)
        if c == "handover":
            return cmd_handover(a.op)
        if c == "report":
            return cmd_report(a.op, a.by, a.status, a.text, a.observation)
        if c == "stop":
            return cmd_stop(a.op, a.reason)
        if c == "observe":
            return cmd_observe(a.rid, text_of(), a.source, a.user)
        if c == "baseline":
            return cmd_baseline(a.rid, a.observation, a.user)
        if c == "drift":
            return cmd_drift(a.rid, a.json)
        if c == "journal":
            return cmd_journal_verify() if a.sub == "verify" else cmd_journal_show(a.op, max(1, min(a.limit, 500)))
        if c == "crypto":
            return cmd_crypto_add(text_of()) if a.sub == "add" else cmd_crypto_report(a.json)
    except (Refused, PlaceError) as e:
        print(str(e), file=sys.stderr)
        return 1
    return 2


if __name__ == "__main__":
    sys.exit(main())
