"""Serve the original ULex app with an offline provider and local Supabase."""

import argparse
import os
from pathlib import Path


def create_app():
    os.environ["APP_ENV"] = "local-mock-ai"
    os.environ["NO_PROXY"] = "127.0.0.1"
    from app.core.config import MOCK_AI_ENV, MOCK_AI_SUPABASE_URL, settings

    if (settings.APP_ENV != MOCK_AI_ENV or settings.SUPABASE_URL != MOCK_AI_SUPABASE_URL
            or settings.OPENAI_API_KEY or (settings.API_HOST, settings.API_PORT) != ("127.0.0.1", 8102)):
        raise RuntimeError("The offline AI launcher requires the isolated loopback profile.")
    from app.services import openai_service
    from local_mock_ai import mock_client

    openai_service._get_client = mock_client
    from app.main import app

    app.state.mock_ai_installed = True
    return app


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixture-pdf", type=Path, help="Write the synthetic lesson to a new file and exit.")
    args = parser.parse_args()
    if args.fixture_pdf is not None:
        # Importing fixture code does not perform any network operation.
        from local_mock_ai import fixture_pdf

        with args.fixture_pdf.open("xb") as stream:
            stream.write(fixture_pdf())
        return
    import uvicorn

    uvicorn.run(create_app(), host="127.0.0.1", port=8102, proxy_headers=False, access_log=False)


if __name__ == "__main__":
    main()
