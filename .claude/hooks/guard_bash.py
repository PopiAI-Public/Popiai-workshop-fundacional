#!/usr/bin/env python3
"""PreToolUse [Bash] — barandillas sobre comandos de shell (fail-open).

1. `git push` cuyo destino efectivo sea una rama protegida → bloqueado (flujo por PR).
2. Lectura/copia de ficheros de secretos por shell → bloqueada (el deny de
   settings.json solo cubre Read/Edit/Write, no Bash).
3. Escrituras por shell sobre fixtures protegidos (golden/baselines) → bloqueadas.
4. Guardia de documentación: `git commit` / `gh pr create` con código tocado y
   docs de handoff sin tocar → bloqueado (si docsGuard.enabled).
"""
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import popi_lib as L
except Exception:
    sys.exit(0)


def push_target(cmd, root):
    m = re.search(r"(^|[;&|\s])git(\s+-C\s+\S+)?\s+push\b(.*)", cmd)
    if not m:
        return None
    rest = m.group(3)
    toks = []
    for tok in rest.split():
        if tok in (";", "&&", "||", "|"):
            break
        if tok.startswith("-"):
            continue
        toks.append(tok)
        if len(toks) == 2:
            break
    target = toks[1] if len(toks) >= 2 else ""
    target = target.split(":")[-1]
    if not target or target == "HEAD":
        try:
            target = subprocess.run(["git", "-C", root, "branch", "--show-current"], capture_output=True, text=True, timeout=5).stdout.strip()
        except Exception:
            target = ""
    return target


READ_VERBS = r"(^|[;&|\s])(grep|egrep|fgrep|rg|cat|bat|head|tail|less|more|nl|sed|awk|cut|sort|uniq|strings|xxd|od|hexdump|base64|tee|cp|mv|rsync|scp|curl|dd|printenv|env|source)(\s|$)|(node|python3?|ruby|perl)\s+-[ec]|(^|\s)\.\s"
WRITE_VERBS = r"(>>?\s*\S+)|sed\s+-[a-zA-Z]*i|(^|[;&|\s])(tee|mv|cp|rm)\s"


def main():
    inp = L.read_input()
    cmd = (inp.get("tool_input") or {}).get("command") or ""
    if not cmd:
        L.allow()
    root = L.repo_root(L.project_dir(inp))
    cfg, has_cfg = L.load_config(root)
    if not root:
        L.allow()

    # 1. push a ramas protegidas
    protected = cfg["git"]["protectedBranches"] or []
    target = push_target(cmd, root)
    if target and target in protected:
        integ = cfg["git"]["integrationBranch"]
        L.block(
            f"Push a '{target}' bloqueado: las ramas protegidas ({', '.join(protected)}) solo reciben cambios por PR.\n"
            f"Crea una rama y abre un PR:\n\n    git checkout -b feat/<nombre>\n    git push -u origin feat/<nombre>\n    gh pr create --base {integ}\n"
        )

    # 2. secretos por shell
    secret_pats = cfg["security"]["secretFilePatterns"]
    allow_pats = cfg["security"]["secretAllowlist"]
    tokens = re.findall(r"[\w./\-@*]+", cmd)
    touched_secret = [t for t in tokens if L.match_any(t, secret_pats) and not L.match_any(t, allow_pats)]
    if touched_secret and re.search(READ_VERBS, cmd):
        L.block(
            "Lectura/copia de ficheros de secretos bloqueada por shell: " + ", ".join(sorted(set(touched_secret))) + "\n"
            "Usa el fichero de ejemplo (.env.example) como referencia de estructura. Los nombres de variables sí; los valores jamás."
        )

    # 3. fixtures protegidos
    fix_pats = cfg["protectedFixtures"]["patterns"] or []
    if fix_pats:
        touched_fix = [t for t in tokens if L.match_any(t, fix_pats)]
        if touched_fix and re.search(WRITE_VERBS, cmd):
            how = cfg["protectedFixtures"].get("howToUpdate") or "regrábalos desde el generador real (ver CLAUDE.md)."
            L.block(
                "Escritura por shell sobre fixtures/baselines protegidos bloqueada: " + ", ".join(sorted(set(touched_fix))) + "\n"
                "Los baselines son contratos: no se editan a mano. Para actualizarlos: " + how
            )

    # 4. guardia de documentación en commit / PR
    dg = cfg["docsGuard"]
    if dg.get("enabled") and re.search(r"git\s+commit|gh\s+pr\s+create", cmd):
        marker = dg.get("bypassMarker") or "[no-doc-impact]"
        if marker in cmd or "SKIP_DOCS_GUARD=1" in cmd:
            L.allow()
        try:
            branch = subprocess.run(["git", "-C", root, "branch", "--show-current"], capture_output=True, text=True, timeout=5).stdout.strip()
            if not branch or branch in protected:
                L.allow()
            integ = cfg["git"]["integrationBranch"]
            prod = cfg["git"]["productionBranch"]
            base = ""
            for ref in (f"origin/{integ}", integ, f"origin/{prod}", prod):
                r = subprocess.run(["git", "-C", root, "merge-base", "HEAD", ref], capture_output=True, text=True, timeout=5)
                if r.returncode == 0:
                    base = r.stdout.strip()
                    break
            # Sin rama base conocida, se evalúa solo lo que va en este commit (staged + unstaged).
            diffs = [["diff", "--name-only", "--cached"], ["diff", "--name-only"]]
            if base:
                diffs.insert(0, ["diff", "--name-only", base, "HEAD"])
            files = set()
            for args in diffs:
                out = subprocess.run(["git", "-C", root] + args, capture_output=True, text=True, timeout=10).stdout
                files.update(l.strip() for l in out.splitlines() if l.strip())
            code = sorted(f for f in files if L.match_any(f, dg["codeGlobs"]) and not L.is_test_path(f, cfg))
            docs = sorted(f for f in files if L.match_any(f, dg["docsGlobs"]))
            if code and not docs:
                msg = dg.get("message") or "esta rama modifica código pero no actualiza la documentación de handoff."
                L.block(
                    "⛔ GUARDIA DE DOCUMENTACIÓN: " + msg + "\n\nFicheros de código cambiados en la rama:\n  " + "\n  ".join(code[:15]) +
                    "\n\nAntes de commitear: (1) actualiza los docs (" + ", ".join(dg["docsGlobs"]) + ") e inclúyelos en la rama, o "
                    f"(2) si el cambio no tiene impacto documental, añade el marcador {marker} al mensaje de commit y reintenta."
                )
        except SystemExit:
            raise
        except Exception:
            L.allow()
    L.allow()


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception:
        sys.exit(0)
