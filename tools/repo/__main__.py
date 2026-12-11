"""Allow executing tools/repo directly via `python tools/repo <command>`."""

from __future__ import annotations

import sys
from pathlib import Path

# Support both `python -m tools.repo` and `python tools/repo`.
if __package__ in (None, ""):
    repo_root = Path(__file__).resolve().parents[2]
    if str(repo_root) not in sys.path:
        sys.path.insert(0, str(repo_root))
    from tools.repo.cli import main
else:
    from .cli import main

raise SystemExit(main())
