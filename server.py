"""Wispbyte entry point for SHAMLAN AI."""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

# Wispbyte's allocated application port for this server.
os.environ.setdefault("SHAMLAN_WEB_HOST", "0.0.0.0")
os.environ.setdefault("SHAMLAN_WEB_PORT", "9974")

from shamlan_ai.web import serve  # noqa: E402


if __name__ == "__main__":
    serve()
