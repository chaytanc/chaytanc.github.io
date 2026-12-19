import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import wall  # noqa: E402

wall.GDELT_GAP = 0  # no waiting between GDELT calls in tests
wall.GDELT_RETRY = 0
