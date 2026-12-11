"""Utilidades compartidas por los hooks del plugin popi.

Principio: un hook roto NUNCA bloquea la sesión. Toda función pública captura
sus propios errores y devuelve valores neutros ("permitir"). La única
excepción son los guards del bucle aislado (guard_loop.py), que son
fail-closed a propósito cuando LOOP_ROLE está definido.
"""
import fnmatch
import json
import os
import subprocess
import sys

CONFIG_REL = ".claude/popi.json"

DEFAULTS = {
    "git": {
        "integrationBranch": "staging",
        "productionBranch": "main",
        "protectedBranches": ["main", "staging"],
    },
    "verify": {
        "canonicalCheck": "",
        "stopCheck": "",
        "runOnStop": False,
        "srcGlobs": ["src/**", "*/src/**", "apps/*/src/**", "packages/*/src/**"],
        "testGlobs": ["**/*.test.*", "**/*.spec.*", "**/__tests__/**", "**/tests/**", "**/test/**", "**/fixtures/**"],
        "sourceExtensions": ["ts", "tsx", "js", "jsx", "py", "kt", "swift", "go", "rb", "java"],
    },
    "security": {
        "secretFilePatterns": [
            "**/.env", "**/.env.*", "**/*credentials*", "**/*apikey*", "**/*secret*",
            "**/*.pem", "**/*.p12", "**/*keystore*", "**/google-services.json",
            "**/GoogleService-Info.plist", "**/local.properties",
        ],
        "secretAllowlist": ["**/.env.example", "**/.env.sample", "**/.env.template", "**/*.example"],
    },
    "protectedFixtures": {"patterns": [], "howToUpdate": ""},
    "docsGuard": {"enabled": False, "codeGlobs": [], "docsGlobs": [], "bypassMarker": "[no-doc-impact]", "message": ""},
    "wiki": {"enabled": False, "dir": ".claude/wiki", "indexRule": ".claude/rules/always/knowledge-wiki.md", "nudgeThreshold": 3},
    "testingPyramid": {"enabled": True, "nudgeThreshold": 2},
    "prSecurityReview": True,
}


def read_input():
    try:
        raw = sys.stdin.read()
        return json.loads(raw) if raw.strip() else {}
    except Exception:
        return {}


def project_dir(hook_input=None):
    for candidate in (os.environ.get("CLAUDE_PROJECT_DIR"), (hook_input or {}).get("cwd"), os.getcwd()):
        if candidate and os.path.isdir(candidate):
            return candidate
    return os.getcwd()


def repo_root(start):
    try:
        out = subprocess.run(["git", "-C", start, "rev-parse", "--show-toplevel"], capture_output=True, text=True, timeout=5)
        if out.returncode == 0:
            return out.stdout.strip()
    except Exception:
        pass
    return None


def _merge(base, override):
    out = dict(base)
    for k, v in (override or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _merge(out[k], v)
        else:
            out[k] = v
    return out


def load_config(root):
    """Devuelve (config, existe). Sin fichero → defaults y existe=False."""
    if not root:
        return _merge(DEFAULTS, {}), False
    path = os.path.join(root, CONFIG_REL)
    if not os.path.isfile(path):
        return _merge(DEFAULTS, {}), False
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
        return _merge(DEFAULTS, data), True
    except Exception:
        return _merge(DEFAULTS, {}), False


def match_any(path, patterns):
    """fnmatch con soporte razonable de '**' (fnmatch ya trata '*' como comodín amplio)."""
    if not path or not patterns:
        return False
    norm = path.replace("\\", "/")
    while norm.startswith("./"):
        norm = norm[2:]
    for pat in patterns:
        p = pat.replace("\\", "/")
        if fnmatch.fnmatch(norm, p) or fnmatch.fnmatch(norm, p.replace("**/", "")) or fnmatch.fnmatch(os.path.basename(norm), p.replace("**/", "")):
            return True
    return False


def changed_files(root):
    """Ficheros tocados en el working tree: modificados vs HEAD + untracked individuales."""
    try:
        a = subprocess.run(["git", "-C", root, "diff", "--name-only", "HEAD"], capture_output=True, text=True, timeout=10).stdout
        b = subprocess.run(["git", "-C", root, "ls-files", "--others", "--exclude-standard"], capture_output=True, text=True, timeout=10).stdout
        return sorted({line.strip() for line in (a + "\n" + b).splitlines() if line.strip()})
    except Exception:
        return []


def is_test_path(path, cfg):
    return match_any(path, cfg["verify"]["testGlobs"])


def is_source_path(path, cfg):
    ext = path.rsplit(".", 1)[-1] if "." in path else ""
    if ext not in cfg["verify"]["sourceExtensions"]:
        return False
    if is_test_path(path, cfg):
        return False
    return match_any(path, cfg["verify"]["srcGlobs"])


def block(message, event="PreToolUse"):
    """Bloquea la acción. Contrato multi-CLI:
    - Claude Code y Codex: exit 2 + motivo en stderr.
    - GitHub Copilot (hooks PascalCase o camelCase): exit 2 = deny; además se
      emite JSON en stdout con `permissionDecision`/`hookSpecificOutput` para
      que el motivo llegue al agente en todos los formatos.
    """
    msg = message.rstrip()
    sys.stderr.write(msg + "\n")
    try:
        sys.stdout.write(json.dumps({
            "permissionDecision": "deny",
            "permissionDecisionReason": msg,
            "hookSpecificOutput": {"hookEventName": event, "permissionDecision": "deny", "permissionDecisionReason": msg},
        }, ensure_ascii=False))
        sys.stdout.flush()
    except Exception:
        pass
    sys.exit(2)


def block_stop(message):
    """Fuerza otro turno con instrucciones (Stop/SubagentStop/agentStop).
    Claude Code y Codex: exit 2 + stderr. Copilot: JSON `decision: block` + `reason`."""
    msg = message.rstrip()
    sys.stderr.write(msg + "\n")
    try:
        sys.stdout.write(json.dumps({"decision": "block", "reason": msg}, ensure_ascii=False))
        sys.stdout.flush()
    except Exception:
        pass
    sys.exit(2)


def allow():
    sys.exit(0)


def stop_hook_active(hook_input):
    return bool((hook_input or {}).get("stop_hook_active"))


def emit_json(obj):
    sys.stdout.write(json.dumps(obj, ensure_ascii=False))
    sys.stdout.flush()


def target_paths(hook_input):
    """Rutas que toca una herramienta de edición. Claude Code: Edit/Write/MultiEdit
    con tool_input.file_path. Codex: apply_patch con el parche en tool_input.command
    (líneas '*** Add|Update|Delete File: <ruta>' y '*** Move to: <ruta>')."""
    import re
    ti = (hook_input or {}).get("tool_input") or {}
    tool = (hook_input or {}).get("tool_name") or ""
    if tool == "apply_patch" or (not ti.get("file_path") and isinstance(ti.get("command"), str) and "*** Begin Patch" in ti.get("command", "")):
        patch = ti.get("command") or ""
        paths = re.findall(r"^\*\*\* (?:Add|Update|Delete) File: (.+)$", patch, re.M)
        paths += re.findall(r"^\*\*\* Move to: (.+)$", patch, re.M)
        return [p.strip() for p in paths if p.strip()]
    fp = ti.get("file_path")
    return [fp] if fp else []
