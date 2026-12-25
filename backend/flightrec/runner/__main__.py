"""Simulator-only worker process."""

import argparse
import os
import time

from flightrec.db.config import database, profile
from flightrec.runner.worker import claim, step


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--once", action="store_true")
    args = parser.parse_args()
    import signal

    stopping = False

    def stop(*_: object) -> None:
        nonlocal stopping
        stopping = True

    signal.signal(signal.SIGTERM, stop)
    engine = database()
    mode = profile(os.environ)
    try:
        while not stopping:
            lease = claim(engine, mode)
            if lease:
                while not stopping and step(engine, lease):
                    pass
            elif not args.once:
                time.sleep(1)
            if args.once:
                return
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
