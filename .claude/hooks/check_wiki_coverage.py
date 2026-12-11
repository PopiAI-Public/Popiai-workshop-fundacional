#!/usr/bin/env python3
"""Stop — recordatorio (no gate) de cobertura de la wiki de conocimiento tácito:
el turno hizo trabajo sustancial sobre el código y no escribió en la wiki. Una vez por turno."""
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
    w = cfg["wiki"]
    if not root or not has_cfg or not w.get("enabled"):
        L.allow()
    changed = L.changed_files(root)
    wiki_dir = w["dir"].rstrip("/") + "/"
    if any(f.startswith(wiki_dir) or f == w["indexRule"] for f in changed):
        L.allow()
    src = [f for f in changed if L.is_source_path(f, cfg)]
    if len(src) < int(w.get("nudgeThreshold", 3)):
        L.allow()
    L.block_stop(
        f"🧠 Recordatorio de cobertura de la wiki ({w['dir']})\n\n"
        f"Este turno tocó {len(src)} ficheros de código y no escribió nada en la wiki. Si aprendiste un hecho DURABLE y NO-DERIVABLE "
        "(por qué se decidió algo, un gotcha, un callejón sin salida, una trampa cross-cutting), documéntalo con /popi:wiki add:\n"
        f"  1. Fichero nuevo en {w['dir']} con frontmatter (name/description/metadata.type; enforcement en gotcha-*).\n"
        f"  2. Su línea en el índice de {w['indexRule']} (se auto-carga).\n"
        "  3. Enlaces [[slug]] a hechos relacionados.\n"
        "Regla: si deriva del código (rutas/DTOs/límites/constantes) NO lo copies, enlaza a la fuente. Si tiene casa en un spec o en docs/, va ahí.\n"
        "Si en este turno no se aprendió nada durable, ignora este aviso y termina (no volverá a saltar).\n"
    )


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception:
        sys.exit(0)
