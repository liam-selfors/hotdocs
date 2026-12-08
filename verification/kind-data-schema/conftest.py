import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "gen" / "kind-data-schema"))
import kind_data_schema  # noqa: E402,F401
