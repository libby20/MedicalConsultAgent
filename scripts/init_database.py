from __future__ import annotations

import sys


def main() -> None:
    print(
        "Database schema is now managed by Alembic.\n"
        "Run `alembic upgrade head` to migrate schema.\n"
        "Run `python scripts/seed_experts.py` to insert simulated expert demo data.\n"
        "Use `python scripts/seed_experts.py --replace` only when you explicitly want to replace demo data."
    )
    raise SystemExit(1)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit(130)
