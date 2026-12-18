"""Install CodeMind skills locally, with no network or package dependencies."""

import argparse
import stat
import sys
from pathlib import Path


SOURCE = Path(__file__).absolute().parents[1] / "skills"
FILES = ("agents/openai.yaml", "references/state.md", "scripts/codemind.py")
EXTRAS = {
    "project-mentor": (),
    "project-observer": ("scripts/worktree.py",),
    "project-challenge": (),
    "project-mastery": ("scripts/worktree.py", "scripts/route.py",
                        "references/mentor.md", "references/observer.md", "references/challenge.md"),
}
NAMES = tuple(EXTRAS)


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


def install(dest, apply=False):
    dest = dest.expanduser().absolute()
    pending = []
    conflicts = []
    for name, extra in EXTRAS.items():
        files = {}
        for rel in FILES + extra + ("SKILL.md",):
            src = SOURCE / name / rel
            files[rel] = content(src)
            if files[rel] is None:
                raise ValueError(f"Missing source file: {src}")

        target = dest / name
        mode = inspect(target)
        if mode is None:
            print("INSTALL", target)
            pending.append((target, files))
        elif stat.S_ISDIR(mode) and all(content(target / k) == v for k, v in files.items()):
            print("UNCHANGED", target)
        else:
            conflicts.append(str(target))
    if conflicts:
        raise ValueError("Conflict, no changes made: " + ", ".join(conflicts))
    if not apply:
        print("Dry run. Use --apply to install.")
        return

    created = []
    try:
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
    print(f"Installed {len(pending)} skill(s).")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dest", type=Path, default=Path.home() / ".agents" / "skills",
                        help="Skills directory (default: ~/.agents/skills)")
    parser.add_argument("--apply", action="store_true", help="Write missing skills")
    args = parser.parse_args()
    try:
        install(args.dest, args.apply)
    except (OSError, ValueError) as exc:
        parser.exit(1, f"Install failed: {exc}\n")
