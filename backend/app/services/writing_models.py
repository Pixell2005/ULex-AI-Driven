"""Writing-only GPT-5.5 request parameters and context-local payload privacy.

No SDK/dependency upgrade and no global change to other skills' model settings.
"""
from contextlib import contextmanager
from contextvars import ContextVar
import logging
from app.core.config import settings

MODEL = 'gpt-5.5'
FIELDS = {'generation': 'WRITING_GENERATION_MODEL', 'verifier': 'WRITING_VERIFIER_MODEL',
          'evaluation': 'WRITING_EVALUATION_MODEL'}
_private_request = ContextVar('writing_private_provider_request', default=False)


class _PrivateSDKLogFilter(logging.Filter):
    def filter(self, record):
        return not _private_request.get()


# Install fixed, context-aware filters once, not a per-request logger-level change.
# A concurrent non-Writing request retains its normal logging behavior.
for _name in ('openai._base_client', 'openai._response'):
    logging.getLogger(_name).addFilter(_PrivateSDKLogFilter())


@contextmanager
def private_request():
    token = _private_request.set(True)
    try:
        yield
    finally:
        _private_request.reset(token)


def model(component):
    value = getattr(settings, FIELDS[component])
    # Explicit overrides may not silently reactivate an older/unapproved model.
    if value != MODEL:
        raise RuntimeError('Writing requires the approved gpt-5.5 model configuration.')
    return value


async def complete(client, *, component, messages, response_format, output_tokens):
    """Chat API preserves the existing SDK response/parser and strict schema.

    SDK 1.57.4 supports max_completion_tokens and extra_body. The latter carries
    the documented reasoning_effort field absent from its generated signature.
    No temperature/max_tokens/top_p is sent to the reasoning model.
    """
    chosen = model(component)
    with private_request():
        return await client.chat.completions.create(model=chosen, messages=messages,
            response_format=response_format, max_completion_tokens=output_tokens,
            extra_body={'reasoning_effort': 'low'}, store=False)
