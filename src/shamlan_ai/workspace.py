"""Restricted workspace file operations; never expose arbitrary filesystem access."""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any


MAX_FILE_BYTES = 1_000_000
MAX_LIST_ITEMS = 100


class Workspace:
    def __init__(self, root: str | Path | None = None) -> None:
        configured = root or os.getenv("SHAMLAN_WORKSPACE", "workspace")
        self.root = Path(configured).resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def resolve(self, relative_path: str, *, allow_root: bool = False) -> Path:
        raw = Path(relative_path.strip())
        if raw.is_absolute() or not relative_path.strip():
            if allow_root and not relative_path.strip():
                return self.root
            raise ValueError("Workspace paths must be non-empty relative paths.")
        target = (self.root / raw).resolve()
        if target == self.root and not allow_root:
            raise ValueError("The workspace root is not a file path.")
        if self.root not in target.parents and target != self.root:
            raise ValueError("Path escapes the configured workspace.")
        return target

    def read(self, relative_path: str) -> dict[str, Any]:
        target = self.resolve(relative_path)
        if not target.is_file():
            raise FileNotFoundError(relative_path)
        if target.stat().st_size > MAX_FILE_BYTES:
            raise ValueError("File exceeds the 1 MB read limit.")
        return {"path": relative_path, "content": target.read_text(encoding="utf-8")}

    def list(self, relative_path: str = "") -> list[dict[str, str]]:
        target = self.resolve(relative_path, allow_root=True)
        if not target.is_dir():
            raise NotADirectoryError(relative_path)
        items = []
        for item in sorted(target.iterdir(), key=lambda value: value.name.casefold())[:MAX_LIST_ITEMS]:
            resolved = item.resolve()
            if self.root not in resolved.parents and resolved != self.root:
                continue
            items.append({"name": item.name, "type": "directory" if item.is_dir() else "file"})
        return items

    def validate_create(self, argument: str) -> tuple[Path, str, str]:
        relative_path, separator, content = argument.partition("\n")
        if not separator:
            raise ValueError("workspace.create input must be 'relative/path\nfile content'.")
        target = self.resolve(relative_path)
        encoded = content.encode("utf-8")
        if len(encoded) > MAX_FILE_BYTES:
            raise ValueError("New file exceeds the 1 MB write limit.")
        if target.exists():
            raise FileExistsError(relative_path)
        return target, relative_path, content

    def create(self, argument: str) -> dict[str, Any]:
        target, relative_path, content = self.validate_create(argument)
        target.parent.mkdir(parents=True, exist_ok=True)
        # Exclusive creation prevents silently overwriting an existing file.
        with target.open("x", encoding="utf-8", newline="") as stream:
            stream.write(content)
        return {"path": relative_path, "bytes": len(content.encode("utf-8")), "created": True}
