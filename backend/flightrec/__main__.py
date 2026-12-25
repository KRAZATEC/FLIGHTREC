"""Validate the offline development environment without exposing settings."""

import os
import sys
from collections.abc import Mapping
from typing import Final

from flightrec import __version__

_DEFAULTS: Final = {
    "FLIGHTREC_PROFILE": "dev",
    "FLIGHTREC_EXTERNAL_PROVIDERS": "false",
    "FLIGHTREC_EXTERNAL_SCHEDULER": "false",
    "FLIGHTREC_STORE_RAW": "false",
}


def main(environment: Mapping[str, str]) -> int:
    """Fail closed on unsupported settings, including misspelled names."""
    for key, value in environment.items():
        if key.upper().startswith("FLIGHTREC_") and _DEFAULTS.get(key) != value:
            print("Unsupported FLIGHTREC setting for offline development", file=sys.stderr)
            return 4
    print(f"flightrec {__version__} | dev | external providers, scheduling and raw storage off")
    return 0


if __name__ == "__main__":
    sys.exit(main(os.environ))
