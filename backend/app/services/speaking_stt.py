"""Completed-file STT: one call, original bytes, bounded English policy."""
import asyncio
import re
from app.core.config import settings
from app.services import openai_service as provider
from app.services.speaking_media import validate_media
from app.core import transcription_diagnostics as diagnostics

MODELS = frozenset({'gpt-transcribe','whisper-1'})

def model():
    if settings.SPEAKING_STT_MODEL not in MODELS:
        diagnostics.observe(transcript_category='STT_PROVIDER_UNAVAILABLE')
        raise RuntimeError('Speaking transcription is temporarily unavailable.')
    return settings.SPEAKING_STT_MODEL

def validate_transcript(response):
    diagnostics.observe(stage='TRANSCRIPT_VALIDATE')
    text=response if isinstance(response,str) else response.get('text') if isinstance(response,dict) else getattr(response,'text',None)
    if not isinstance(text,str):
        diagnostics.observe(transcript_category='TRANSCRIPT_RESPONSE_INVALID')
        raise RuntimeError('Speaking transcription is temporarily unavailable.')
    text=text.strip()
    if not text or text.casefold() in {'no speech detected','(no speech detected)'}:
        diagnostics.observe(transcript_category='TRANSCRIPT_EMPTY' if not text else 'TRANSCRIPT_NO_SPEECH')
        raise ValueError('No speech was detected. Please record your answer again.')
    if len(text)>10000:
        diagnostics.observe(transcript_category='TRANSCRIPT_TOO_LONG')
        raise ValueError('Speaking transcript could not be validated.')
    languages=response.get('languages') if isinstance(response,dict) else getattr(response,'languages',None)
    known=[]
    if isinstance(languages,list) and len(languages)<=20:
        for item in languages:
            code=item.get('code') if isinstance(item,dict) else getattr(item,'code',None)
            if isinstance(code,str) and re.fullmatch(r'[a-z]{2,3}(?:-[a-z]{2,4})?',code.lower()) and code.lower() not in {'und','unk'}:
                known.append(code.lower())
    if known and not any(code in {'en','eng'} or code.startswith('en-') for code in known):
        diagnostics.observe(transcript_category='TRANSCRIPT_LANGUAGE_INVALID')
        raise ValueError('No usable English was detected. Please record your answer in English.')
    # Conservative rejection only: names/borrowed words/learner accents are not
    # classified. Missing/uncertain provider metadata is not English certification.
    words=re.findall(r'[a-z]+',text.lower())
    foreign={'saya','kami','kamu','mereka','adalah','untuk','dengan','tidak','belajar','porque','estoy','bonjour','avec','vous','nous'}
    english={'i','you','the','a','an','is','are','was','we','my','have','has','am','and','to','of','in','on','it','this','that'}
    if sum(w in foreign for w in words)>=3 and not any(w in english for w in words):
        diagnostics.observe(transcript_category='TRANSCRIPT_LANGUAGE_INVALID')
        raise ValueError('No usable English was detected. Please record your answer in English.')
    diagnostics.observe(stage='TRANSCRIPT_VALID')
    return text

async def transcribe(audio_bytes, filename, content_type):
    selected=model()
    mime,canonical,_=await asyncio.to_thread(validate_media,audio_bytes,content_type)
    diagnostics.observe(stage='STT_PROVIDER')
    try: client=provider._get_client(max_retries=0,timeout=60.0)
    except Exception:
        diagnostics.observe(transcript_category='STT_PROVIDER_UNAVAILABLE')
        raise RuntimeError('Speaking transcription is temporarily unavailable.') from None
    arguments={'model':selected,'file':(canonical,audio_bytes,mime),'response_format':'json'}
    if selected=='gpt-transcribe':
        # SDK 1.57.4 has no named languages argument. Multipart serialization
        # is verified with the installed AsyncOpenAI and MockTransport.
        arguments['extra_body']={'languages':['en']}
    else: arguments['language']='en'
    try:
        diagnostics.observe(provider_started=True)
        from app.services.speaking_models import private_request
        with private_request():
            response=await client.audio.transcriptions.create(**arguments)
        diagnostics.observe(stage='STT_PROVIDER_RETURNED',provider_returned=True)
    except Exception as error:
        diagnostics.observe(transcript_category='STT_PROVIDER_UNAVAILABLE')
        provider._provider_failure('provider_request',error)
        raise RuntimeError('Speaking transcription is temporarily unavailable.') from None
    finally:
        from app.services.speaking_models import close_client
        await close_client(client)
    return validate_transcript(response)
