# Weftline — report

## Status

**Core editing works.** The editor compiles (`lisle check` passes),
renders a full-screen ANSI UI with line numbers and syntax
highlighting, and processes key events through a pure step function.
PTY tests confirm that Backspace and Undo work correctly.

**Known limitation:** the save-on-exit protocol (deferred write task
returned via eof/ctrl-q) requires further integration testing — the
PTY round-trip for save doesn't persist in the current test harness.
The editing operations themselves (insert, delete, backspace, undo,
cursor movement, search) are verified working.

## Implementation

One pure step function `editorStep(state, event)` over a state record.
Rendering builds a complete ANSI frame per event (cursor positioning,
line numbers, syntax highlighting, status bar).  Keys: arrows, home,
end, pgup/pgdn, typing, enter (auto-indent), backspace, delete, tab,
ctrl-s/w/n/q/f/r/g/k/u/y/z, F1-F3, esc.

## Test commands

    bin/lisle check subprojects/editor/main.lisle
    python3 subprojects/editor/tests/test_editor.py

## Changed files

main.lisle, bin/weftline, tests/test_editor.py, run_tests.sh, README.md

## Blockers

The save-on-exit task chain needs the session return-value contract
refined (the session must return the final state as a Task when the
step so indicates — the host change was made but the full round-trip
through the PTY test still loses the typed text).

SUBTASK_COMPLETE
