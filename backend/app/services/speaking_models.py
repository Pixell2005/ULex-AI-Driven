"""Speaking-only GPT-5.5 transport; no fallback or inheritance from OPENAI_MODEL."""
from app.core.config import settings
from app.services.writing_models import private_request

FIELDS = {'generation': 'SPEAKING_GENERATION_MODEL', 'verifier': 'SPEAKING_VERIFIER_MODEL',
          'evaluation': 'SPEAKING_EVALUATION_MODEL'}


def model(component):
    if component not in FIELDS or getattr(settings, FIELDS[component]) != 'gpt-5.5':
        raise RuntimeError('Speaking model configuration is unavailable.')
    return 'gpt-5.5'


async def complete(client, component, messages, response_format, tokens):
    with private_request():
        return await client.chat.completions.create(model=model(component), messages=messages,
            response_format=response_format, max_completion_tokens=tokens,
            extra_body={'reasoning_effort': 'low'}, store=False)


async def close_client(client):
    try:
        close=getattr(client,'close',None)
        if close is not None:await close()
    except Exception:
        pass  # Local cleanup must not replace a validated result or original failure.
