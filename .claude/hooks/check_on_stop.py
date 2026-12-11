#!/usr/bin/env python3
"""Stop / SubagentStop — verificación de fin de turno (fail-open).

Si el turno tocó código fuente y el proyecto declara `verify.stopCheck` (o
`verify.canonicalCheck` con `verify.runOnStop: true`), lo ejecuta. En fallo:
exit 2 con el resumen para que el agente SE PARE E INFORME al usuario — no para
que autocorrija. `stop_hook_active` limita a un reintento por turno.
"""
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import popi_lib as L
except Exception:
    sys.exit(0)


def main():
    inp = L.read_input()
    if L.stop_hook_active(inp):
        L.allow()
    root = L.repo_root(L.project_dir(inp))
    cfg, has_cfg = L.load_config(root)
    if not root or not has_cfg:
        L.allow()
    v = cfg["verify"]
    command = v.get("stopCheck") or (v.get("canonicalCheck") if v.get("runOnStop") else "")
    if not command:
        L.allow()
    changed = L.changed_files(root)
    touched = [f for f in changed if L.is_source_path(f, cfg) or L.is_test_path(f, cfg)]
    if not touched:
        L.allow()
    try:
        out = subprocess.run(command, shell=True, cwd=root, capture_output=True, text=True, timeout=280)
    except subprocess.TimeoutExpired:
        L.allow()
    if out.returncode == 0:
        L.allow()
    tail = "\n".join((out.stdout + "\n" + out.stderr).strip().splitlines()[-30:])
    L.block_stop(
        "Verificación de fin de turno: el hook detectó fallos.\n"
        "PÁRATE e informa al usuario: por qué saltó, qué encontró y las opciones de corrección. NO continúes ni autocorrijas sin su visto bueno.\n"
        f"── `{command}` falló (exit {out.returncode}) ──\n{tail}\n"
    )


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception:
        sys.exit(0)
