#!/usr/bin/env bash
# Verifies Phase 0 landed. Run from anywhere; pass the Aeneas repo path as $1
# or set AENEAS_DIR. Exits non-zero if anything essential is missing.
set -uo pipefail

AENEAS_DIR="${1:-${AENEAS_DIR:-./aeneas}}"
fail=0
ok()   { printf '  \033[32mok\033[0m    %s\n' "$1"; }
bad()  { printf '  \033[31mFAIL\033[0m  %s\n' "$1"; fail=1; }
warn() { printf '  \033[33mwarn\033[0m  %s\n' "$1"; }

echo "== toolchains =="
command -v elan   >/dev/null && ok "elan $(elan --version 2>/dev/null | head -1)" || bad "elan not found"
command -v lake   >/dev/null && ok "lake $(lake --version 2>/dev/null | head -1)" || bad "lake not found (comes with a Lean toolchain)"
command -v rustup >/dev/null && ok "rustup present" || bad "rustup not found"
command -v opam   >/dev/null && ok "opam present"   || warn "opam not found (needed unless you build Aeneas via nix)"
command -v nix    >/dev/null && ok "nix present"    || warn "nix not found (optional shortcut)"

echo "== aeneas checkout: $AENEAS_DIR =="
if [ ! -d "$AENEAS_DIR" ]; then
  bad "directory not found — clone https://github.com/AeneasVerif/aeneas"
else
  TC_FILE="$AENEAS_DIR/backends/lean/lean-toolchain"
  if [ -f "$TC_FILE" ]; then
    AENEAS_TC="$(tr -d '[:space:]' < "$TC_FILE")"
    ok "aeneas pins Lean: $AENEAS_TC"
    if elan toolchain list 2>/dev/null | grep -qF "${AENEAS_TC#leanprover/lean4:}"; then
      ok "that toolchain is installed"
    else
      bad "toolchain not installed: elan toolchain install $AENEAS_TC"
    fi
  else
    bad "missing $TC_FILE"
  fi

  # charon-pin leads with a comment line; the commit is the first non-comment line.
  [ -f "$AENEAS_DIR/charon-pin" ] \
    && ok "charon-pin present ($(grep -v '^#' "$AENEAS_DIR/charon-pin" | tr -d '[:space:]' | cut -c1-12))" \
    || warn "no charon-pin file"

  [ -x "$AENEAS_DIR/bin/aeneas" ] \
    && ok "aeneas binary built" \
    || bad "aeneas binary missing — run 'make' in $AENEAS_DIR"

  [ -d "$AENEAS_DIR/charon" ] \
    && ok "charon checkout present" \
    || bad "no ./charon — run 'make setup-charon' in $AENEAS_DIR"

  # Mathlib cache: if oleans are absent the next build will be an hours-long one.
  MATHLIB_DIR="$AENEAS_DIR/backends/lean/.lake/packages/mathlib"
  if [ -d "$MATHLIB_DIR" ]; then
    n=$(find "$MATHLIB_DIR/.lake/build/lib" -name '*.olean' 2>/dev/null | head -2000 | wc -l | tr -d ' ')
    if [ "${n:-0}" -gt 100 ]; then
      ok "mathlib oleans present ($n+ found) — cache landed"
    else
      bad "mathlib present but few/no oleans — run 'lake exe cache get' in $AENEAS_DIR/backends/lean"
    fi
  else
    warn "mathlib not fetched yet — run 'lake update && lake exe cache get' in $AENEAS_DIR/backends/lean"
  fi
fi

echo "== charon =="
CHARON_BIN="$(command -v charon || echo "$AENEAS_DIR/charon/bin/charon")"
if [ -x "$CHARON_BIN" ]; then
  ok "charon at $CHARON_BIN"
  RT="$AENEAS_DIR/charon/rust-toolchain"
  [ -f "$RT" ] && ok "charon nightly: $(grep -o 'nightly-[0-9-]*' "$RT" | head -1)"
else
  bad "charon binary not found"
fi

echo
[ "$fail" -eq 0 ] && echo "Phase 0 looks good." || echo "Phase 0 incomplete — see FAIL lines above."
exit "$fail"
