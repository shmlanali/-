"""Transactional extension deployment with regression checks and rollback."""
from __future__ import annotations
import os
import shutil
import tempfile
from pathlib import Path
from .evaluation import run_tests, validate_candidate

def apply_candidate(candidate: str | Path, target: str | Path, root: str | Path = ".") -> dict[str, object]:
    base = Path(root).resolve()
    source, destination = Path(candidate).resolve(), (base / target).resolve()
    extension_root = (base / "extensions").resolve()
    if extension_root not in destination.parents:
        raise ValueError("Automatic replacement is restricted to files under extensions/; core files are protected.")
    if base not in source.parents or not source.is_file() or source.suffix != ".py":
        raise ValueError("Candidate must be an existing Python file inside the project.")
    if source == destination:
        raise ValueError("Candidate and target must be different files.")
    before = run_tests(base)
    if not before["passed"]:
        return {"applied": False, "reason": "baseline tests failed; refusing deployment", "tests": before}
    syntax = validate_candidate(source, base)
    if not syntax["passed"]:
        return {"applied": False, "reason": "candidate failed syntax validation", "validation": syntax}
    destination.parent.mkdir(parents=True, exist_ok=True)
    backup = None
    if destination.exists():
        backup = destination.with_name(destination.name + ".shamlan-backup")
        shutil.copy2(destination, backup)
    fd, temp_name = tempfile.mkstemp(prefix=".shamlan-new-", suffix=".py", dir=str(destination.parent))
    os.close(fd)
    staged = Path(temp_name)
    try:
        shutil.copy2(source, staged)
        os.replace(staged, destination)
        after = run_tests(base)
        if not after["passed"]:
            if backup and backup.exists():
                os.replace(backup, destination)
            else:
                destination.unlink(missing_ok=True)
            return {"applied": False, "rolled_back": True, "reason": "post-deployment tests failed", "tests": after}
        if backup and backup.exists():
            backup.unlink()
        return {"applied": True, "rolled_back": False, "target": str(destination.relative_to(base)), "tests": after}
    except Exception:
        if backup and backup.exists():
            os.replace(backup, destination)
        elif destination.exists():
            destination.unlink()
        raise
    finally:
        staged.unlink(missing_ok=True)
