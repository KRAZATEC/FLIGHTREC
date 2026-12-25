"""Local operator provisioning. Never print a bearer to redirected output."""

import argparse
import os
import sys

from sqlalchemy.exc import SQLAlchemyError

from flightrec.db.access import bootstrap
from flightrec.db.config import database, profile


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("bootstrap", "rotate"))
    args = parser.parse_args()
    if not sys.stdout.isatty():
        print("Interactive terminal required for one-time display", file=sys.stderr)
        return 4
    try:
        with database().begin() as conn:
            key = bootstrap(conn, profile(os.environ), rotate=args.action == "rotate")
    except (ValueError, SQLAlchemyError):
        print(
            "Operator setup failed. Check migrations, profile and operator state.",
            file=sys.stderr,
        )
        return 4
    print(key)
    return 0


if __name__ == "__main__":
    sys.exit(main())
