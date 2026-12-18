"""Read-only Git endpoint snapshots. Persist signatures, never source or diffs."""

from __future__ import annotations

import hashlib
import os
import re
import stat
import subprocess
from pathlib import Path

_SKIP_DIRS = {
    ".git", ".aws", ".ssh", ".gnupg", ".venv", "venv", "node_modules",
    "__pycache__", ".cache", ".vs", ".gradle", "build", "cmakefiles", "out",
    "obj", "dist", "target", "coverage", ".pytest_cache", ".mypy_cache",
}
_SKIP_EXT = {
    ".pem", ".key", ".p12", ".pfx", ".jks", ".kdbx", ".gpg", ".keystore",
    ".pyc", ".o", ".dll", ".so", ".exe", ".pdb", ".obj", ".lib", ".class",
    ".db", ".sqlite", ".sqlite3", ".zip", ".tar", ".gz", ".log",
}
_SKIP_NAMES = {".netrc", "_netrc", ".npmrc", ".pypirc", "id_rsa", "id_ecdsa", "id_ed25519"}
_SECRET = re.compile(r"(^|[-_.])(secrets?|credentials?|tokens?|passwords?)([-_.]|$)")
_OID = re.compile(r"[0-9a-f]{40}(?:[0-9a-f]{24})?")


def _included(name: str) -> bool:
    *parents, leaf = name.casefold().split("/")
    return bool(leaf and ".." not in parents and not Path(name).is_absolute()
                and not any(p in _SKIP_DIRS or p.startswith("cmake-build-")
                            or _SECRET.search(p) for p in parents)
                and not leaf.startswith(".env") and leaf not in _SKIP_NAMES
                and not _SECRET.search(leaf) and Path(leaf).suffix not in _SKIP_EXT)


def _git(root: Path, *args: str, check=True) -> subprocess.CompletedProcess:
    # Avoid incidental index refreshes, filesystem monitors and external diffs.
    proc = subprocess.run(
        ["git", "--no-optional-locks", "-c", "core.fsmonitor=false",
         "-c", "core.untrackedCache=false", *args], cwd=root, capture_output=True,
    )
    if check and proc.returncode:
        raise ValueError("Git snapshot unavailable; check the working tree and permissions")
    return proc


def _listing(root: Path) -> tuple:
    raw = _git(root, "status", "--porcelain=v2", "-z", "--branch",
               "--no-ahead-behind", "--no-renames", "--ignore-submodules=all",
               "--untracked-files=all").stdout
    head = branch = None
    pending = {}
    for row in raw.split(b"\0"):
        if row.startswith(b"# branch.oid "):
            oid = row[13:].decode("ascii")
            head = None if oid == "(initial)" else oid
        elif row.startswith(b"# branch.head "):
            ref = row[14:].decode()
            branch = None if ref == "(detached)" else ref
        elif row and not row.startswith(b"# "):
            # Ordinary, unmerged and untracked entries. Keep spaces in filenames.
            columns = {b"1": 8, b"u": 10, b"?": 1}.get(row[:1])
            if not columns:
                raise ValueError("Unsupported Git status entry")
            parts = row.split(b" ", columns)
            name = parts[-1].decode()
            if _included(name):
                pending[name] = b" ".join(parts[:-1])
    return head, branch, pending


def _stamp(root: Path, name: str):
    path = root
    try:
        for part in name.split("/"):
            path = path / part
            info = path.lstat()
            if (stat.S_ISLNK(info.st_mode) or
                    getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT):
                return None
    except (FileNotFoundError, NotADirectoryError):
        return None
    if not stat.S_ISREG(info.st_mode):
        return None
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns


def _fingerprint(root: Path, name: str, flags: bytes, stamp) -> str:
    digest = hashlib.sha256(flags + b"\0")
    if stamp is not None:
        # Never follow an existing link. Refuse a swapped leaf where supported.
        fd = os.open(root / name, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
                     | getattr(os, "O_BINARY", 0) | getattr(os, "O_NONBLOCK", 0))
        with os.fdopen(fd, "rb") as source:
            if not stat.S_ISREG(os.fstat(source.fileno()).st_mode):
                raise FileNotFoundError("File replaced during snapshot")
            for chunk in iter(lambda: source.read(131072), b""):
                digest.update(chunk)
    return digest.hexdigest()


def _delta(root, old, head, branch, files):
    if old is None:
        return "baseline", []
    if (not isinstance(old, dict) or old.get("version") != 1
            or "head" not in old or "branch" not in old or old["branch"] != branch
            or not isinstance(old.get("files"), dict)):
        return "rebase", []
    before = old["head"]
    changed = {name for name in old["files"].keys() | files.keys()
               if old["files"].get(name) != files.get(name) and _included(name)}
    if before != head:
        if head is None:
            return "rebase", []
        if before is None:
            output = _git(root, "ls-tree", "-rz", "--name-only", head)
        else:
            if (not isinstance(before, str) or not _OID.fullmatch(before) or
                    _git(root, "merge-base", "--is-ancestor", before, head, check=False).returncode):
                return "rebase", []
            output = _git(root, "diff", "--no-ext-diff", "--no-textconv", "--no-renames",
                          "--name-only", "-z", before, head, "--")
        changed.update(path for path in output.stdout.decode().split("\0") if _included(path))
    return ("changed" if changed or before != head else "unchanged"), sorted(changed)


def scan(root: Path, previous: dict | None) -> tuple[dict, dict]:
    """Compare Git root endpoints, discarding a snapshot if the worktree moves."""
    root = Path(root).resolve()
    head, branch, pending = _listing(root)
    old = previous if isinstance(previous, dict) else {}
    report = dict(status="unstable", paths=[], old_head=old.get("head"), head=head,
                  old_branch=old.get("branch"), branch=branch)
    try:
        stamps = {path: _stamp(root, path) for path in pending}
        files = {p: _fingerprint(root, p, flags, stamps[p]) for p, flags in pending.items()}
        status, paths = _delta(root, previous, head, branch, files)
        if (_listing(root) != (head, branch, pending)
                or any(_stamp(root, p) != stamp for p, stamp in stamps.items())):
            return old, report
    except (FileNotFoundError, NotADirectoryError):
        return old, report
    report.update(status=status, paths=paths)
    return dict(version=1, head=head, branch=branch, files=files), report
