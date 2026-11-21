"""Explicit legacy-text test seam; NOT the active native-PDF implementation.

Historical v1 source-ID/JSON-mode regression fixtures contain text and chat SDK
responses, not PDFs/Responses wires. Execute their real retained v1 generator
through this fixture-only seam. Native route tests independently forbid local
extraction and exercise the real Responses transport. Never install at runtime.
"""
from contextlib import contextmanager
from unittest.mock import Mock, patch


@contextmanager
def legacy_generation_route():
    from app.routes import ai
    from app.core import generation_diagnostics as diag
    from app.services import writing_task, writing_source
    def fixture(path):
        assert isinstance(ai.extract_from_private_storage, Mock), 'A synthetic text fixture is required'
        result=ai.extract_from_private_storage('materials',path)
        diag.stage('PDF_EXTRACTION');diag.note(extracted_characters=len(result.text))
        return result.text
    async def generate(text,level,identity,recent=None,scores=None):
        if not text.strip():
            raise ValueError('Empty synthetic legacy source')
        selected=writing_source.select_writing_source(text,identity['owner_id'],identity['material_id'],identity['action_id'])
        return await writing_task.generate(selected,level,identity,recent,scores)
    with patch('app.services.writing_pdf.fetch',side_effect=fixture),patch('app.services.writing_pdf.generate',side_effect=generate):
        yield
