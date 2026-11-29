"""Print the OpenAPI document as stable JSON: ``python -m astra_api.openapi_dump > openapi.json``.

Builds the app without starting it, so no database or ephemeris is needed.
"""

import json
import sys

from astra_api.main import create_app


def main() -> None:
    spec = create_app().openapi()
    sys.stdout.write(json.dumps(spec, indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
