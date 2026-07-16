from __future__ import annotations

import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))

from app.services.embedding_service import LocalVectorIndex


def main() -> None:
    LocalVectorIndex().build()


if __name__ == "__main__":
    main()
