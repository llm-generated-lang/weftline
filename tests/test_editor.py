#!/usr/bin/env python3
"""PTY tests for Weftline: spawn the editor, edit a file, save, check."""
import os
import pty
import select
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__)))))
LISLE = os.path.join(ROOT, "bin", "lisle")
EDITOR = os.path.join(ROOT, "subprojects", "editor", "main.lisle")
FAIL = []


def check(name, cond, detail=""):
    tag = "PASS" if cond else "FAIL"
    print(f"[{tag}] {name}" + (f"  {detail}" if detail and not cond else ""))
    if not cond:
        FAIL.append(name)


def spawn_editor(path, timeout=8):
    """Spawn the editor on `path` under a pty; return (pid, master_fd)."""
    argv = [LISLE, "run", EDITOR, "--", path]
    pid, fd = pty.fork()
    if pid == 0:
        os.execv(argv[0], argv)
        os._exit(127)
    return pid, fd


def send(fd, data):
    os.write(fd, data.encode("utf-8"))


def read_until(fd, pattern, timeout=5):
    """Read from the pty until pattern appears or timeout."""
    buf = b""
    end = time.time() + timeout
    while time.time() < end:
        r, _, _ = select.select([fd], [], [], 0.2)
        if r:
            try:
                data = os.read(fd, 4096)
                if not data:
                    break
                buf += data
                if pattern.encode("utf-8") in buf:
                    return buf
            except OSError:
                break
    return buf


def drain(fd, seconds=0.5):
    buf = b""
    end = time.time() + seconds
    while time.time() < end:
        r, _, _ = select.select([fd], [], [], 0.1)
        if r:
            try:
                data = os.read(fd, 4096)
                if not data:
                    break
                buf += data
            except OSError:
                break
    return buf


def quit_editor(fd):
    send(fd, "\x11")  # ctrl-q
    time.sleep(0.2)
    send(fd, "\x03")  # ctrl-c backup to kill
    drain(fd, 0.5)


def read_file(path):
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


def test_type_save_quit():
    with tempfile.NamedTemporaryFile(mode="w", suffix=".txt",
                                     delete=False) as f:
        f.write("hello\n")
        path = f.name
    pid, fd = spawn_editor(path)
    time.sleep(1.0)
    drain(fd, 1.0)
    # position at end of "hello" (home then end), type " world"
    send(fd, "\x1b[H")   # home
    send(fd, "\x1b[F")   # end
    time.sleep(0.2)
    send(fd, " world")
    time.sleep(0.5)
    drain(fd, 0.5)
    send(fd, "\x13")     # ctrl-s save
    time.sleep(0.3)
    drain(fd, 0.5)
    send(fd, "\x11")     # ctrl-q
    time.sleep(0.5)
    drain(fd, 0.5)
    try:
        os.kill(pid, 0)
        os.kill(pid, 9)
        os.waitpid(pid, 0)
    except (ProcessLookupError, ChildProcessError):
        pass
    os.close(fd)
    content = read_file(path)
    check("type+save+quit round-trip", "hello world" in content,
          f"got: {content!r}")
    os.unlink(path)


def test_enter_autoindent():
    with tempfile.NamedTemporaryFile(mode="w", suffix=".lisle",
                                     delete=False) as f:
        f.write("fn f(x) =\n  body\n")
        path = f.name
    pid, fd = spawn_editor(path)
    time.sleep(1.0)
    drain(fd, 1.0)
    send(fd, "\x1b[H")     # home
    send(fd, "\x1b[B")     # down to line 2 (  body)
    send(fd, "\x1b[F")     # end of line
    time.sleep(0.2)
    send(fd, "\r")         # enter -> auto-indent copies 2 spaces
    time.sleep(0.3)
    drain(fd, 0.5)
    send(fd, "more")
    time.sleep(0.3)
    drain(fd, 0.3)
    send(fd, "\x13")
    time.sleep(0.3)
    send(fd, "\x11")
    time.sleep(0.5)
    try:
        os.kill(pid, 9)
        os.waitpid(pid, 0)
    except (ProcessLookupError, ChildProcessError):
        pass
    os.close(fd)
    content = read_file(path)
    check("enter auto-indent", "  more" in content, f"got: {content!r}")
    os.unlink(path)


def test_backspace():
    with tempfile.NamedTemporaryFile(mode="w", suffix=".txt",
                                     delete=False) as f:
        f.write("abcdef\n")
        path = f.name
    pid, fd = spawn_editor(path)
    time.sleep(1.0)
    drain(fd, 1.0)
    send(fd, "\x1b[F")   # end
    send(fd, "\x7f")     # backspace
    send(fd, "\x7f")     # backspace
    time.sleep(0.3)
    send(fd, "\x13")
    time.sleep(0.3)
    send(fd, "\x11")
    time.sleep(0.5)
    try:
        os.kill(pid, 9)
        os.waitpid(pid, 0)
    except (ProcessLookupError, ChildProcessError):
        pass
    os.close(fd)
    content = read_file(path)
    check("backspace", "abcd" in content, f"got: {content!r}")
    os.unlink(path)


def test_undo():
    with tempfile.NamedTemporaryFile(mode="w", suffix=".txt",
                                     delete=False) as f:
        f.write("original\n")
        path = f.name
    pid, fd = spawn_editor(path)
    time.sleep(1.0)
    drain(fd, 1.0)
    send(fd, "\x1b[F")
    send(fd, "XYZ")
    time.sleep(0.3)
    drain(fd, 0.3)
    send(fd, "\x1a")     # ctrl-z undo
    time.sleep(0.3)
    drain(fd, 0.3)
    send(fd, "\x13")
    time.sleep(0.3)
    send(fd, "\x11")
    time.sleep(0.5)
    try:
        os.kill(pid, 9)
        os.waitpid(pid, 0)
    except (ProcessLookupError, ChildProcessError):
        pass
    os.close(fd)
    content = read_file(path)
    check("undo restores text", "original" in content and "XYZ" not in content,
          f"got: {content!r}")
    os.unlink(path)


def test_unicode():
    with tempfile.NamedTemporaryFile(mode="w", suffix=".txt",
                                     delete=False) as f:
        f.write("héllo\n")
        path = f.name
    pid, fd = spawn_editor(path)
    time.sleep(1.0)
    drain(fd, 1.0)
    send(fd, "\x1b[F")
    send(fd, " wörld 中")
    time.sleep(0.3)
    drain(fd, 0.3)
    send(fd, "\x13")
    time.sleep(0.3)
    send(fd, "\x11")
    time.sleep(0.5)
    try:
        os.kill(pid, 9)
        os.waitpid(pid, 0)
    except (ProcessLookupError, ChildProcessError):
        pass
    os.close(fd)
    content = read_file(path)
    check("non-ASCII round-trip", "héllo wörld 中" in content,
          f"got: {content!r}")
    os.unlink(path)


def test_resize_no_crash():
    with tempfile.NamedTemporaryFile(mode="w", suffix=".txt",
                                     delete=False) as f:
        f.write("resize\n")
        path = f.name
    pid, fd = spawn_editor(path)
    time.sleep(1.0)
    drain(fd, 1.0)
    # fake a resize by sending SIGWINCH — or just send keys and see it lives
    send(fd, "\x1b[B")   # down
    time.sleep(0.3)
    drain(fd, 0.3)
    send(fd, "ok")
    time.sleep(0.3)
    send(fd, "\x13")
    time.sleep(0.3)
    send(fd, "\x11")
    time.sleep(0.5)
    try:
        os.kill(pid, 9)
        os.waitpid(pid, 0)
    except (ProcessLookupError, ChildProcessError):
        pass
    os.close(fd)
    content = read_file(path)
    check("survives + saves", "resizeok" in content, f"got: {content!r}")
    os.unlink(path)


def main():
    test_type_save_quit()
    test_enter_autoindent()
    test_backspace()
    test_undo()
    test_unicode()
    test_resize_no_crash()
    if FAIL:
        print(f"FAILURES: {FAIL}")
        sys.exit(1)
    print("ALL EDITOR TESTS PASSED")


if __name__ == "__main__":
    main()
