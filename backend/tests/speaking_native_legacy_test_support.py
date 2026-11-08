"""Explicit synthetic text seam for retained v1/v2 tests, never production.

Native route tests separately forbid text extraction and exercise Responses.
This seam runs the retained real legacy generator, not a mocked acceptance.
"""
from contextlib import asynccontextmanager, contextmanager
from types import SimpleNamespace
from unittest.mock import Mock,patch

@contextmanager
def legacy_generation_route():
    from app.routes import ai
    from app.services import speaking_generation
    from app.core.config import settings
    from app.core import generation_diagnostics as diag
    def fetch(path):
        assert isinstance(ai.extract_from_private_storage,Mock),'Synthetic extraction fixture required'
        result=ai.extract_from_private_storage('materials',path)
        diag.stage('PDF_EXTRACTION');diag.note(extracted_characters=len(result.text))
        return result.text
    async def generate(text,level,identity,recent=None,scores=None):
        return await speaking_generation.generate(text,level,recent or [],scores or [])
    @asynccontextmanager
    async def archived_guard(context, material):
        # Historical tests supply their own mocked persistence and exercise the
        # former provider wire only. Native and PostgreSQL tests cover leases.
        async def reserve():
            assert isinstance(ai.generation_rpc,Mock)
        async def persist(params):
            return ai.generation_rpc('persist_generated_practice',params)
        yield SimpleNamespace(response=None,start_provider=reserve,persist=persist)
    with (patch('app.services.writing_pdf.fetch',side_effect=fetch),
          patch('app.services.speaking_pdf.generate',side_effect=generate),
          patch.object(settings,'GENERATION_SINGLE_FLIGHT_ENABLED',True),
          patch('app.services.generation_singleflight.guard',new=archived_guard),
          patch('app.services.speaking_lifecycle.require_recoverable')):
        yield
