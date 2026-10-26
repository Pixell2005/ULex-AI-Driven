"""Explicit synthetic text seam for retained v1/v2 tests, never production.

Native route tests separately forbid text extraction and exercise Responses.
This seam runs the retained real legacy generator, not a mocked acceptance.
"""
from contextlib import contextmanager
from unittest.mock import Mock,patch

@contextmanager
def legacy_generation_route():
    from app.routes import ai
    from app.services import speaking_source,speaking_generation
    from app.core import generation_diagnostics as diag
    def fetch(path):
        assert isinstance(ai.extract_from_private_storage,Mock),'Synthetic extraction fixture required'
        result=ai.extract_from_private_storage('materials',path)
        diag.stage('PDF_EXTRACTION');diag.note(extracted_characters=len(result.text))
        return result.text
    async def generate(text,level,identity,recent=None,scores=None):
        return await speaking_generation.generate(text,level,recent or [],scores or [])
    with patch('app.services.writing_pdf.fetch',side_effect=fetch),patch('app.services.speaking_pdf.generate',side_effect=generate):
        yield
