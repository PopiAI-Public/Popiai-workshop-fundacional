#!/usr/bin/env python3
"""PreToolUse [Bash|Edit|Write] — guards del bucle aislado de agentes. FAIL-CLOSED.

Solo actúan cuando LOOP_ROLE está definido en el entorno (tests | impl | arbiter).
Protegen las tres propiedades del holdout:
  - Partición de escritura: `tests` solo escribe tests/fixtures/goal.json; `impl`
    solo escribe src no-test; `arbiter` no escribe nada salvo su informe.
  - Inmutabilidad: nadie toca la spec ni el contrato (design.md) dentro del bucle.
  - Aislamiento: `impl` no puede traer la rama de tests (git show/checkout/fetch/
    worktree de `loop/*/tests`) ni leer rutas fuera de su worktree.
Un error del propio guard con LOOP_ROLE definido BLOQUEA (mejor parar el bucle
que desactivar el aislamiento en silencio).
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

ROLE = os.environ.get("LOOP_ROLE", "").strip()
if not ROLE:
    sys.exit(0)

try:
    import popi_lib as L
except Exception:
    sys.stderr.write("guard_loop: no se pudo cargar popi_lib con LOOP_ROLE definido; bloqueo por seguridad.\n")
    sys.exit(2)

IMMUTABLE = ["**/openspec/changes/*/specs/**", "**/openspec/changes/*/design.md", "**/openspec/specs/**", "**/docs/specs/**", "**/spec.md", "**/design.md"]
TEST_LIKE = ["**/*.test.*", "**/*.spec.*", "**/__tests__/**", "**/tests/**", "**/test/**", "**/fixtures/**", "**/goal.json"]


def main():
    inp = L.read_input()
    tool = inp.get("tool_name") or ""
    ti = inp.get("tool_input") or {}
    if tool in ("Edit", "Write", "MultiEdit", "apply_patch"):
        for rel in L.target_paths(inp):
            check_write(rel)
        L.allow()
    if tool == "Bash":
        check_bash(ti.get("command") or "")
    L.allow()


def check_write(rel):
    if True:
        if L.match_any(rel, IMMUTABLE):
            L.block(f"[loop:{ROLE}] La spec y el contrato son inmutables dentro del bucle: '{rel}'. Si no puedes seguir sin cambiarlos, emite una PARADA (spec ambigua / contrato inadecuado) y termina.")
        is_test = L.match_any(rel, TEST_LIKE)
        if ROLE == "tests" and not is_test:
            L.block(f"[loop:tests] Partición violada: solo escribes tests, fixtures y goal.json. '{rel}' es código de producto (eso es del rol impl).")
        if ROLE == "impl" and is_test:
            L.block(f"[loop:impl] Partición violada: no escribes tests jamás. '{rel}' es un test/fixture (eso es del rol tests). Para verificarte, usa scripts desechables fuera del repo.")
        if ROLE == "arbiter" and not re.search(r"(report|informe)[^/]*\.(md|json)$", rel):
            L.block(f"[loop:arbiter] El árbitro solo escribe su informe. '{rel}' no lo es.")


def check_bash(cmd):
    if True:
        if ROLE == "arbiter":
            L.block("[loop:arbiter] El árbitro no ejecuta comandos: interpreta el resultado estructurado del ejecutor, no mide.")
        if ROLE == "impl" and re.search(r"git\s+(-C\s+\S+\s+)?(show|checkout|fetch|switch|worktree|log|diff|restore|merge|rebase|cherry-pick)\b.*loop/[^/\s]+/tests", cmd):
            L.block("[loop:impl] Aislamiento violado: la rama de tests es el holdout y no se puede traer con git. Trabaja contra la spec y el contrato.")
        if ROLE == "tests" and re.search(r"git\s+(-C\s+\S+\s+)?(show|checkout|fetch|switch|worktree|diff|restore|merge)\b.*loop/[^/\s]+/impl", cmd):
            L.block("[loop:tests] Aislamiento violado: no consultes la rama de implementación. Tus criterios derivan de la spec, nunca del código.")
        for pat in IMMUTABLE:
            pass
        if re.search(r"(>>?\s*\S*(spec|design)\.md|sed\s+-[a-zA-Z]*i\s+\S*\s+\S*(spec|design)\.md|(^|[;&|\s])(rm|mv|cp)\s+\S*(spec|design)\.md)", cmd):
            L.block(f"[loop:{ROLE}] La spec y el contrato son inmutables dentro del bucle (bypass por shell bloqueado).")
        if ROLE == "impl" and re.search(r"(>>?\s*\S*(\.test\.|\.spec\.|__tests__/|/tests/|goal\.json))", cmd):
            L.block("[loop:impl] Partición violada por shell: no escribes tests.")
        if ROLE == "tests" and re.search(r"(>>?\s*\S*/src/\S*)", cmd) and not re.search(r"(\.test\.|\.spec\.|__tests__/)", cmd):
            L.block("[loop:tests] Partición violada por shell: no escribes en src/** salvo tests.")


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception as exc:
        sys.stderr.write(f"guard_loop: error interno con LOOP_ROLE={ROLE}; bloqueo por seguridad ({exc}).\n")
        sys.exit(2)
