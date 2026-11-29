"""Local, git-ignored model configuration for the SHAMLAN web UI."""
from __future__ import annotations

import os
import tempfile
from pathlib import Path
from urllib.parse import urlparse

_ALLOWED = {
    "SHAMLAN_LOCAL_BASE_URL", "SHAMLAN_LOCAL_MODEL",
    "SHAMLAN_PRIMARY_BASE_URL", "SHAMLAN_PRIMARY_MODEL", "SHAMLAN_PRIMARY_API_KEY",
    *{f"SHAMLAN_ADVISOR_{slot}_{field}" for slot in ("1", "2", "3")
      for field in ("NAME", "BASE_URL", "MODEL", "API_KEY")},
}
_MAX = 4096


def _clean(value: object, field: str) -> str:
    if not isinstance(value, str):
        raise ValueError(f"{field} must be text")
    value = value.strip()
    if len(value) > _MAX or "\n" in value or "\r" in value:
        raise ValueError(f"{field} is too long or contains a newline")
    return value


def _validate_url(value: str, field: str) -> None:
    if not value:
        return
    parsed = urlparse(value)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname or parsed.username or parsed.password:
        raise ValueError(f"{field} must be a valid http(s) base URL without embedded credentials")


def save_model_settings(data: dict[str, object], path: str | Path = ".env") -> dict[str, object]:
    """Validate and atomically persist model settings locally; never return secrets."""
    if not isinstance(data, dict):
        raise ValueError("settings must be an object")
    updates: dict[str, str] = {}
    for key, raw in data.items():
        if key not in _ALLOWED:
            raise ValueError(f"unsupported setting: {key}")
        value = _clean(raw, key)
        if value:
            updates[key] = value

    local_base = updates.get("SHAMLAN_LOCAL_BASE_URL", os.getenv("SHAMLAN_LOCAL_BASE_URL", ""))
    local_model = updates.get("SHAMLAN_LOCAL_MODEL", os.getenv("SHAMLAN_LOCAL_MODEL", ""))
    if bool(local_base) != bool(local_model):
        raise ValueError("local model requires both base URL and model name")
    _validate_url(local_base, "SHAMLAN_LOCAL_BASE_URL")

    primary_base = updates.get("SHAMLAN_PRIMARY_BASE_URL", os.getenv("SHAMLAN_PRIMARY_BASE_URL", ""))
    primary_model = updates.get("SHAMLAN_PRIMARY_MODEL", os.getenv("SHAMLAN_PRIMARY_MODEL", ""))
    if bool(primary_base) != bool(primary_model):
        raise ValueError("cloud primary requires both base URL and model name")
    _validate_url(primary_base, "SHAMLAN_PRIMARY_BASE_URL")

    for slot in ("1", "2", "3"):
        base_key = f"SHAMLAN_ADVISOR_{slot}_BASE_URL"
        model_key = f"SHAMLAN_ADVISOR_{slot}_MODEL"
        base = updates.get(base_key, os.getenv(base_key, ""))
        model = updates.get(model_key, os.getenv(model_key, ""))
        if bool(base) != bool(model):
            raise ValueError(f"advisor {slot} requires both base URL and model name")
        _validate_url(base, base_key)

    env_path = Path(path)
    existing: dict[str, str] = {}
    if env_path.exists():
        for line in env_path.read_text(encoding="utf-8").splitlines():
            stripped = line.strip()
            if stripped and not stripped.startswith("#") and "=" in stripped:
                key, value = stripped.split("=", 1)
                existing[key.strip()] = value.strip().strip('"').strip("'")
    existing.update(updates)
    content = "".join(f"{key}={value}\n" for key, value in existing.items())
    env_path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(prefix=".shamlan-env-", dir=str(env_path.parent), text=True)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            stream.write(content)
        try:
            os.chmod(temp_name, 0o600)
        except OSError:
            pass
        os.replace(temp_name, env_path)
    finally:
        if os.path.exists(temp_name):
            os.unlink(temp_name)

    for key, value in updates.items():
        os.environ[key] = value
    return {
        "saved": True,
        "local_model_configured": bool(local_model),
        "cloud_primary_configured": bool(primary_model),
        "advisors_configured": sum(
            bool(os.getenv(f"SHAMLAN_ADVISOR_{slot}_BASE_URL") and os.getenv(f"SHAMLAN_ADVISOR_{slot}_MODEL"))
            for slot in ("1", "2", "3")
        ),
        "secrets_written_to_repository": False,
    }
