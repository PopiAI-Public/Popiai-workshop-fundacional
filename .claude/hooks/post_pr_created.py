#!/usr/bin/env python3
"""PostToolUse [Bash] — tras `gh pr create`, pide a Claude que ejecute /security-review y
publique el resultado como comentario del PR. El hook no lanza agentes: emite un
systemMessage con la instrucción (patrón de greenjacket)."""
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import popi_lib as L
except Exception:
    sys.exit(0)


def main():
    inp = L.read_input()
    cmd = (inp.get("tool_input") or {}).get("command") or ""
    if "gh pr create" not in cmd:
        L.allow()
    root = L.repo_root(L.project_dir(inp))
    cfg, _ = L.load_config(root)
    if not cfg.get("prSecurityReview", True):
        L.allow()
    resp = inp.get("tool_response")
    text = resp if isinstance(resp, str) else json.dumps(resp or {}, ensure_ascii=False)
    m = re.search(r"https://github\.com/([^/\s]+/[^/\s]+)/pull/(\d+)", text)
    if not m:
        L.allow()
    repo, num = m.group(1), m.group(2)
    L.emit_json({
        "systemMessage": (
            f"PR #{num} creado ({m.group(0)}). Ejecuta ahora /security-review sobre los cambios y publica el resultado completo "
            f"como comentario del PR con `gh pr comment {num} --repo {repo} --body <review>`, titulado '## 🔒 Security Review'. "
            "Si hay hallazgos HIGH, corrígelos, commitea y pushea antes de dar el PR por listo."
        )
    })
    L.allow()


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception:
        sys.exit(0)
