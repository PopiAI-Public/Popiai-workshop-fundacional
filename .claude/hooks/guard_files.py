#!/usr/bin/env python3
"""PreToolUse [Edit|Write|MultiEdit] — protege secretos y fixtures/baselines (fail-open)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import popi_lib as L
except Exception:
    sys.exit(0)


def main():
    inp = L.read_input()
    paths = L.target_paths(inp)
    if not paths:
        L.allow()
    root = L.repo_root(L.project_dir(inp))
    cfg, _ = L.load_config(root)
    for path in paths:
        rel = os.path.relpath(os.path.realpath(path), os.path.realpath(root)) if root and os.path.isabs(path) else path
        if L.match_any(rel, cfg["security"]["secretFilePatterns"]) and not L.match_any(rel, cfg["security"]["secretAllowlist"]):
            L.block(f"BLOQUEADO: '{rel}' es un fichero de secretos/credenciales. No se lee ni se edita desde el agente. Si necesitas la estructura, usa el .env.example.")
        fix = cfg["protectedFixtures"]
        if fix["patterns"] and L.match_any(rel, fix["patterns"]):
            how = fix.get("howToUpdate") or "regrábalos desde el generador real (ver CLAUDE.md)."
            L.block(f"Edición directa de baseline/fixture protegido bloqueada: '{rel}'. Son contratos y solo se actualizan regrabando: {how}\nSi el cambio de output no era intencionado, corrige el generador, no el baseline.")
    L.allow()


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception:
        sys.exit(0)
