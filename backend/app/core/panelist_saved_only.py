"""Saved-Only ingress and outbound side-effect restrictions for Full Staging."""
import re

from starlette.datastructures import MutableHeaders
from starlette.responses import JSONResponse

from app.core.config import MOCK_AI_ENV, settings


_READS = frozenset({'/health', '/api/auth/me'})
_UUID = r'[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}'
_REVIEW = re.compile(rf'/api/ai/review/{_UUID}')
_PASSWORD_RESET = re.compile(rf'/api/admin/accounts/(?:student|teacher)/{_UUID}/password-reset')
# The evaluation handler checks the stored skill before any provider work. The
# abandon handler only updates owned Speaking state without using a provider.
_LOCAL_PRACTICE_POST = re.compile(rf'/api/ai/(?:evaluate|evaluate/speaking-resume/{_UUID}|speaking/abandon/{_UUID})')
_LIVE_PRACTICE_POST = re.compile(rf'/api/ai/(?:exercise|transcribe|tts/session/{_UUID}|speaking/start-new/{_UUID})')


class PanelistSavedOnly:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        full = settings.APP_ENV == 'staging-full' and not settings.PANELIST_SAVED_ONLY_MODE
        mock_ai = settings.APP_ENV == MOCK_AI_ENV
        if not (settings.PANELIST_SAVED_ONLY_MODE or full or mock_ai) or scope['type'] not in ('http', 'websocket'):
            await self.app(scope, receive, send)
            return

        if scope['type'] == 'websocket':
            await send({'type': 'websocket.close', 'code': 1008})
            return

        path = scope['path']
        method = scope['method']
        blocked = None
        if mock_ai:
            headers = dict(scope['headers'])
            if (not getattr(scope['app'].state, 'mock_ai_installed', False)
                    or (scope.get('client') or (None,))[0] != '127.0.0.1'
                    or headers.get(b'host') != b'127.0.0.1:8102'
                    or headers.get(b'origin') not in (None, b'http://127.0.0.1:8545', b'http://127.0.0.1:8102')):
                blocked = ('staging_feature_disabled', 'The offline AI profile requires its local launcher.')
            elif method == 'POST' and _PASSWORD_RESET.fullmatch(path.rstrip('/')):
                blocked = ('staging_email_blocked', 'Email is disabled in the offline AI profile.')
        elif full:
            target = path.rstrip('/')
            if method == 'POST' and _PASSWORD_RESET.fullmatch(target):
                blocked = ('staging_email_blocked', 'Staging email and account setup require separate approval.')
            elif (target.startswith('/api/ai/') and method not in ('GET', 'HEAD', 'OPTIONS')
                  and not (method == 'POST' and (
                      _LOCAL_PRACTICE_POST.fullmatch(target)
                      or (settings.STAGING_LIVE_AI_ENABLED and _LIVE_PRACTICE_POST.fullmatch(target))
                  ))):
                blocked = ('staging_feature_disabled', 'AI provider actions are disabled in Full Staging.')
        elif method != 'GET' or not (path in _READS or _REVIEW.fullmatch(path)):
            blocked = ('panelist_saved_only', 'This demo only supports saved results. Open History to view completed practice.')

        if blocked:
            code, message = blocked
            response = JSONResponse(
                {'detail': {'code': code, 'message': message}},
                status_code=503,
                headers={'Cache-Control': 'no-store'},
            )
            await response(scope, receive, send)
            return

        async def no_store(message):
            if message['type'] == 'http.response.start':
                MutableHeaders(scope=message)['Cache-Control'] = 'no-store'
            await send(message)

        await self.app(scope, receive, no_store)
