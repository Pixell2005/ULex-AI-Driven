"""Launch the isolated, local-only staging backend."""

import argparse
import os

import uvicorn


def main(*, full: bool = False) -> None:
    os.environ["APP_ENV"] = "staging-full" if full else "staging"
    from app.core.config import settings

    uvicorn.run("app.main:app", host=settings.API_HOST, port=settings.API_PORT, workers=1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--full", action="store_true", help="Enable Full Staging on loopback. Live AI requires a backend opt-in.")
    args = parser.parse_args()
    main(full=args.full)
