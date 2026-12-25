"""Generate the reference schema offline without credentials or a database connection."""

import json

from sqlalchemy import create_engine

from flightrec.api import application

if __name__ == "__main__":
    engine = create_engine("postgresql+psycopg://")
    print(
        json.dumps(
            application(engine, "dev").openapi(), sort_keys=True, indent=2, allow_nan=False
        )
    )
    engine.dispose()
