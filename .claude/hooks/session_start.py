#!/usr/bin/env python3
"""SessionStart — si estamos en un repo git sin .claude/popi.json, sugiere /popi:setup.
Si la wiki está activa, recuerda leer el índice antes de tocar un área. Solo inyecta contexto."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import popi_lib as L
except Exception:
    sys.exit(0)


def main():
    inp = L.read_input()
    root = L.repo_root(L.project_dir(inp))
    if not root:
        L.allow()
    cfg, has_cfg = L.load_config(root)
    if not has_cfg:
        L.emit_json({"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": (
            "[popi] Este repositorio no tiene `.claude/popi.json`, así que las guardas del plugin popi (ramas protegidas, secretos, "
            "fixtures, verificación de fin de turno, wiki) están en modo por defecto. Si el usuario quiere configurar el proyecto con las "
            "prácticas del equipo, sugiere ejecutar `/popi:setup` (una vez; no lo ejecutes sin que lo pida)."
        )}})
        L.allow()
    parts = []
    g = cfg["git"]
    parts.append(f"[popi] Proyecto configurado. Rama de integración: `{g['integrationBranch']}`; producción: `{g['productionBranch']}`; protegidas: {', '.join(g['protectedBranches'])} (solo por PR). Nunca crear rama, push, PR ni merge sin petición explícita del usuario.")
    if cfg["verify"].get("canonicalCheck"):
        parts.append(f"Veredicto canónico de verificación: `{cfg['verify']['canonicalCheck']}`. Informa solo de checks realmente ejecutados.")
    if cfg["wiki"].get("enabled"):
        parts.append(f"Wiki de conocimiento tácito en `{cfg['wiki']['dir']}`; su índice vive en `{cfg['wiki']['indexRule']}` (auto-cargado). Antes de tocar un área, lee la ficha relevante si el índice la menciona.")
    L.emit_json({"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": " ".join(parts)}})
    L.allow()


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception:
        sys.exit(0)
