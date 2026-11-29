"""Offline model catalog and safe Ollama model management."""
from __future__ import annotations

import shutil
import subprocess
from typing import Any

from .settings import save_model_settings

OLLAMA_BASE_URL = "http://127.0.0.1:11434/v1"

# Model weights are downloaded to Ollama's local model store, never committed to Git.
MODEL_CATALOG: dict[str, dict[str, str]] = {
    "qwen3.5:0.8b": {"label": "Qwen 3.5 0.8B", "size": "نحو 1.2 GB", "profile": "أجهزة محدودة جداً"},
    "qwen3.5:2b": {"label": "Qwen 3.5 2B", "size": "نحو 2.7 GB", "profile": "خفيف"},
    "qwen3.5:4b": {"label": "Qwen 3.5 4B", "size": "نحو 3.3 GB", "profile": "متوازن ومناسب كبداية"},
    "qwen3.5:9b": {"label": "Qwen 3.5 9B", "size": "نحو 6.6 GB", "profile": "أقوى ويتطلب ذاكرة أكبر"},
    "qwen3.5:27b": {"label": "Qwen 3.5 27B", "size": "نحو 17 GB", "profile": "أجهزة قوية"},
    "deepseek-r1:1.5b": {"label": "DeepSeek R1 1.5B", "size": "نحو 1.1 GB", "profile": "استدلال خفيف"},
    "deepseek-r1:7b": {"label": "DeepSeek R1 7B", "size": "نحو 4.7 GB", "profile": "استدلال متوسط"},
    "gemma4:e2b": {"label": "Gemma 4 E2B", "size": "نحو 4.6–7.5 GB", "profile": "متعدد الوسائط"},
    "gemma4:12b": {"label": "Gemma 4 12B", "size": "نحو 7.7–8 GB", "profile": "متعدد الوسائط وأقوى"},
    "gpt-oss:20b": {"label": "OpenAI gpt-oss 20B", "size": "نحو 14 GB", "profile": "استدلال ومهام وكيلة؛ ذاكرة كبيرة"},
    "qwen3-coder:30b": {"label": "Qwen 3 Coder 30B", "size": "نحو 19 GB", "profile": "برمجة؛ ذاكرة كبيرة"},
}


def _ollama_path() -> str:
    path = shutil.which("ollama")
    if not path:
        raise RuntimeError("Ollama غير مثبت. ثبّته أولاً ثم أعد المحاولة.")
    return path


def list_local_models() -> dict[str, Any]:
    """Return installed Ollama models and a curated offline catalog."""
    try:
        result = subprocess.run(
            [_ollama_path(), "list"], check=True, capture_output=True,
            text=True, timeout=20,
        )
        installed = [line.split()[0] for line in result.stdout.splitlines()[1:] if line.split()]
        return {
            "ollama_installed": True,
            "installed": installed,
            "catalog": [
                {"id": model_id, **details, "installed": model_id in installed}
                for model_id, details in MODEL_CATALOG.items()
            ],
            "base_url": OLLAMA_BASE_URL,
        }
    except RuntimeError as exc:
        return {
            "ollama_installed": False, "installed": [], "catalog": [
                {"id": model_id, **details, "installed": False}
                for model_id, details in MODEL_CATALOG.items()
            ], "note": str(exc),
        }
    except subprocess.SubprocessError as exc:
        return {"ollama_installed": True, "installed": [], "error": type(exc).__name__}


def install_model(model_id: str) -> dict[str, Any]:
    """Download only an explicitly allow-listed model from the Ollama registry."""
    if model_id not in MODEL_CATALOG:
        raise ValueError("النموذج غير موجود في القائمة المعتمدة.")
    result = subprocess.run(
        [_ollama_path(), "pull", model_id], check=False, capture_output=True,
        text=True, timeout=21600,
    )
    if result.returncode:
        detail = (result.stderr or result.stdout or "Ollama pull failed")[-1200:]
        raise RuntimeError(detail)
    return {"ok": True, "model": model_id, "downloaded": True,
            "message": "تم تنزيل أوزان النموذج إلى مخزن Ollama المحلي."}


def activate_model(model_id: str) -> dict[str, Any]:
    """Select an already-downloaded model as SHAMLAN's offline language model."""
    if model_id not in MODEL_CATALOG:
        raise ValueError("النموذج غير موجود في القائمة المعتمدة.")
    state = list_local_models()
    if not state.get("ollama_installed"):
        raise RuntimeError("Ollama غير مثبت.")
    if model_id not in state.get("installed", []):
        raise ValueError("نزّل النموذج أولاً باستخدام install-model.")
    return save_model_settings({
        "SHAMLAN_LOCAL_BASE_URL": OLLAMA_BASE_URL,
        "SHAMLAN_LOCAL_MODEL": model_id,
    })
