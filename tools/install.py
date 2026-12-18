"""Install CodeMind skills locally, with no network or package dependencies."""

import argparse
import hashlib
import stat
import sys
import tempfile
from pathlib import Path


SOURCE = Path(__file__).absolute().parents[1] / "skills"
FILES = ("agents/openai.yaml", "references/state.md", "scripts/codemind.py")
EXTRAS = {
    "project-mentor": (),
    "project-observer": ("scripts/worktree.py",),
    "project-challenge": (),
    "project-mastery": (
        "scripts/worktree.py", "scripts/route.py", "scripts/stage.py", "scripts/development.py",
        "references/mentor.md", "references/observer.md", "references/challenge.md",
        "references/development.md",
    ),
}
NAMES = tuple(EXTRAS)
# Fingerprint of the complete project-mastery directory shipped in tag v0.2.0.
MASTERY_V2 = "1068631c30ee862437611032d395fd64b2e4c5408075a63adf9ae9a380d28e70"


def inspect(path):
    """Reject links, Windows junctions and unusual files before reading or writing."""
    if ".." in path.parts:
        raise ValueError(f"Use a path without '..': {path}")
    for part in (*reversed(path.parents), path):
        try:
            info = part.lstat()
        except FileNotFoundError:
            return None
        reparse = getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
        if stat.S_ISLNK(info.st_mode) or reparse:
            raise ValueError(f"Refusing link or reparse point: {part}")
    return info.st_mode


def content(path):
    mode = inspect(path)
    if mode is None:
        return None
    if not stat.S_ISREG(mode):
        raise ValueError(f"Expected a regular file: {path}")
    return path.read_bytes()


def fingerprint(files):
    digest = hashlib.sha256()
    for name, data in sorted(files.items()):
        digest.update(name.encode() + b"\0" + hashlib.sha256(data).digest())
    return digest.hexdigest()


def installed(target, allowed):
    """Read only recognized files. Any extra entry prevents replacement."""
    mode = inspect(target)
    if mode is None or not stat.S_ISDIR(mode):
        return None
    directories = {Path(rel).parent.as_posix() for rel in allowed}
    files = {}
    stack = [target]
    while stack:
        for path in stack.pop().iterdir():
            rel = path.relative_to(target).as_posix()
            if rel == "scripts/__pycache__":
                # Ignore only regular Python cache files. Backups retain the entire folder.
                mode = inspect(path)
                if mode is None or not stat.S_ISDIR(mode):
                    return None
                for cached in path.iterdir():
                    mode = inspect(cached)
                    if mode is None or not stat.S_ISREG(mode) or cached.suffix != ".pyc":
                        return None
            elif rel in directories:
                mode = inspect(path)
                if mode is None or not stat.S_ISDIR(mode):
                    return None
                stack.append(path)
            elif rel in allowed:
                files[rel] = content(path)
                if files[rel] is None:
                    return None
            else:
                return None
    return files


def install(dest, apply=False):
    dest = dest.expanduser().absolute()
    pending = []
    upgrade = None
    conflicts = []
    for name, extra in EXTRAS.items():
        files = {}
        for rel in FILES + extra + ("SKILL.md",):
            src = SOURCE / name / rel
            files[rel] = content(src)
            if files[rel] is None:
                raise ValueError(f"Missing source file: {src}")

        target = dest / name
        if inspect(target) is None:
            print("INSTALL", target)
            pending.append((target, files))
            continue
        current = installed(target, files)
        if current == files:
            print("UNCHANGED", target)
        elif name == "project-mastery" and current and fingerprint(current) == MASTERY_V2:
            print("UPGRADE", target, "(v0.2.0 -> v0.3.0, backup outside skills)")
            upgrade = target, files
        else:
            conflicts.append(str(target))
    if conflicts:
        raise ValueError("Conflict, no changes made: " + ", ".join(conflicts))
    if not apply:
        print("Dry run. Use --apply to install.")
        return

    created = []
    try:
        if upgrade:
            folder = Path(tempfile.mkdtemp(prefix=".codemind-backup-v0.2.0-", dir=str(dest.parent)))
            created.append((folder, None))
            staged = folder / "incoming"
            pending.append((staged, upgrade[1]))
        for target, files in pending:
            for parent in reversed(target.parents):
                if inspect(parent) is None:
                    parent.mkdir()
                    created.append((parent, None))
            target.mkdir()  # Exclusive even if another install ran after preflight.
            created.append((target, None))
            for rel, data in files.items():
                path = target / rel
                if inspect(path.parent) is None:
                    path.parent.mkdir()
                    created.append((path.parent, None))
                with path.open("xb") as stream:
                    created.append((path, data))
                    stream.write(data)
        if upgrade:
            target, files = upgrade
            if installed(staged, files) != files:
                raise ValueError("Staged skill changed before upgrade.")
            backup = folder / target.name
            target.rename(backup)
            try:
                # Check the actual directory we moved in case another writer intervened.
                if fingerprint(installed(backup, files) or {}) != MASTERY_V2:
                    raise ValueError("The old skill changed during upgrade.")
                if inspect(target) is not None:
                    raise ValueError(f"Concurrent install at {target}")
                staged.rename(target)
            except BaseException:
                try:
                    if inspect(target) is None:
                        backup.rename(target)
                finally:
                    if backup.exists():
                        print("Original retained at", backup, file=sys.stderr)
                raise
    except BaseException:
        # Never recursively delete a skill or remove a changed file.
        for path, expected in reversed(created):
            try:
                if expected is None:
                    if inspect(path) is not None:
                        path.rmdir()
                elif content(path) == expected:
                    path.unlink()
                else:
                    print("Review incomplete file:", path, file=sys.stderr)
            except (OSError, ValueError) as error:
                print("Rollback skipped:", error, file=sys.stderr)
        raise
    if upgrade:
        print("BACKUP", backup)
    print(f"Installed {len(pending)} skill(s).")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dest", type=Path, default=Path.home() / ".agents" / "skills",
                        help="Skills directory (default: ~/.agents/skills)")
    parser.add_argument("--apply", action="store_true",
                        help="Install missing skills and upgrade stock v0.2.0 with backup")
    args = parser.parse_args()
    try:
        install(args.dest, args.apply)
    except (OSError, ValueError) as exc:
        parser.exit(1, f"Install failed: {exc}\n")
