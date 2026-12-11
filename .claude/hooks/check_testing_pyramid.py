#!/usr/bin/env python3
"""Stop — recordatorio (no gate) de la pirámide de verificación: el turno escribió
código de producto pero no tocó ninguna capa de test. Una vez por turno."""
import os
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
    if not root or not has_cfg or not cfg["testingPyramid"].get("enabled", True):
        L.allow()
    changed = L.changed_files(root)
    if any(L.is_test_path(f, cfg) for f in changed):
        L.allow()
    prod = [f for f in changed if L.is_source_path(f, cfg)]
    if len(prod) < int(cfg["testingPyramid"].get("nudgeThreshold", 2)):
        L.allow()
    L.block_stop(
        "🧪 Recordatorio de la pirámide de verificación\n\n"
        f"Este turno tocó {len(prod)} ficheros de producto y ninguna capa de test. Antes de terminar, valora qué verificación necesita el cambio "
        "(árbol de decisión en .claude/rules/always/testing-pyramid.md):\n"
        "  • ¿Lógica pura nueva? → unit test que mate sus ramas.\n"
        "  • ¿Generador/serializador con output contractual? → fixture golden.\n"
        "  • ¿Opción nueva de UI? → E2E opción-al-menos-una-vez.\n"
        "  • ¿Página/ruta nueva? → smoke de presencia + gate de auth.\n"
        "  • ¿Bugfix? → test de regresión que reproduzca el fallo exacto.\n"
        "Si el cambio genuinamente no necesita test (config, copy, refactor sin rama nueva), ignora este aviso y termina (no vuelve a saltar).\n"
    )


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception:
        sys.exit(0)
