import argparse
import json
import os
import time

from flightrec.db.config import database, profile
from flightrec.operations import tick


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--once", action="store_true")
    args = parser.parse_args()
    engine = database()
    try:
        while True:
            n = tick(engine, profile(os.environ))
            print(json.dumps(dict(event="scheduler.tick", queued=n)), flush=True)
            if args.once:
                break
            time.sleep(30)
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
