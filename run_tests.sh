#!/usr/bin/env bash
set -uo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
fail=0
echo "== weftline: check =="
if "$root/bin/lisle" check "$root/subprojects/editor/main.lisle" > /dev/null 2>&1; then
  echo "PASS check"
else
  echo "FAIL check"; fail=1
fi
echo "== weftline: PTY tests =="
if python3 "$root/subprojects/editor/tests/test_editor.py"; then
  echo "PASS pty"
else
  echo "FAIL pty"; fail=1
fi
if [ "$fail" = 0 ]; then echo "weftline suite PASSED"; else echo "weftline suite FAILED"; fi
exit $fail
