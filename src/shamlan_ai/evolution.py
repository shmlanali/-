"""Transactional extension deployment with regression checks and rollback."""
from __future__ import annotations
import os
import shutil
import tempfile
from pathlib import Path
from datetime import datetime, timezone
from uuid import uuid4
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
        backup_dir = base / "data" / "evolution_backups"
        backup_dir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
        backup = backup_dir / f"{destination.name}.{stamp}.{uuid4().hex[:8]}.bak"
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
                shutil.copy2(backup, destination)
            else:
                destination.unlink(missing_ok=True)
            return {"applied": False, "rolled_back": True, "reason": "post-deployment tests failed", "tests": after}
        return {"applied": True, "rolled_back": False, "target": str(destination.relative_to(base)),
                "backup": str(backup.relative_to(base)) if backup else None, "tests": after}
    except Exception:
        if backup and backup.exists():
            shutil.copy2(backup, destination)
        elif destination.exists():
            destination.unlink()
        raise
    finally:
        staged.unlink(missing_ok=True)


def restore_extension(backup: str | Path, target: str | Path, root: str | Path = ".") -> dict[str, object]:
    """Restore a retained extension backup, keeping the current version if tests fail."""
    base = Path(root).resolve()
    backup_path = (base / backup).resolve()
    destination = (base / target).resolve()
    backup_root = (base / "data" / "evolution_backups").resolve()
    extension_root = (base / "extensions").resolve()
    if backup_root not in backup_path.parents or not backup_path.is_file() or backup_path.suffix != ".bak":
        raise ValueError("Backup must be an existing .bak file under data/evolution_backups/.")
    if extension_root not in destination.parents:
        raise ValueError("Restoration is restricted to files under extensions/.")
    if not destination.parent.exists():
        raise ValueError("Extension target directory does not exist.")
    before = run_tests(base)
    if not before["passed"]:
        return {"restored":False,"reason":"baseline tests failed; refusing restoration","tests":before}
    current = None
    if destination.exists():
        current = destination.with_name(destination.name + ".restore-current")
        shutil.copy2(destination,current)
    fd,temp_name=tempfile.mkstemp(prefix=".shamlan-restore-",suffix=".py",dir=str(destination.parent))
    os.close(fd)
    staged=Path(temp_name)
    try:
        shutil.copy2(backup_path,staged)
        os.replace(staged,destination)
        after=run_tests(base)
        if not after["passed"]:
            if current and current.exists(): shutil.copy2(current,destination)
            else: destination.unlink(missing_ok=True)
            return {"restored":False,"rolled_back":True,"reason":"restored version failed regression tests","tests":after}
        return {"restored":True,"target":str(destination.relative_to(base)),"backup":str(backup_path.relative_to(base)),"tests":after}
    except Exception:
        if current and current.exists(): shutil.copy2(current,destination)
        else: destination.unlink(missing_ok=True)
        raise
    finally:
        staged.unlink(missing_ok=True)
        if current and current.exists(): current.unlink()
