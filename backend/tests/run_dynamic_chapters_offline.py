"""Run only isolated chapter/material tests; external HTTP/socket calls denied."""
import os,sys,socket,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
os.chdir(ROOT/'backend');sys.path[:0]=[str(ROOT/'backend'),str(ROOT/'backend/tests')]
sys.dont_write_bytecode=True
os.environ.update(APP_ENV='test',SUPABASE_URL='https://offline.invalid',SUPABASE_SERVICE_ROLE_KEY='offline',
                  OPENAI_API_KEY='offline',GENERATION_DIAGNOSTICS='false')
import httpx
attempts=[]
def deny(*a,**k):attempts.append(1);raise AssertionError('EXTERNAL_NETWORK_FORBIDDEN')
async def adeny(*a,**k):deny()
httpx.HTTPTransport.handle_request=deny;httpx.AsyncHTTPTransport.handle_async_request=adeny
from contextvars import ContextVar
pair=ContextVar('pair',default=False);connect=socket.socket.connect;socketpair=socket.socketpair
def safe_connect(sock,address):
    if pair.get() and isinstance(address,tuple) and address[0] in ('127.0.0.1','::1'):return connect(sock,address)
    deny()
def safe_pair(*a,**k):
    token=pair.set(True)
    try:return socketpair(*a,**k)
    finally:pair.reset(token)
socket.socket.connect=safe_connect;socket.socketpair=safe_pair;socket.create_connection=deny
suite=unittest.defaultTestLoader.loadTestsFromNames(sys.argv[1:] or ['test_dynamic_chapters','test_material_rotation'])
result=unittest.TextTestRunner(verbosity=2).run(suite)
print('EXTERNAL_NETWORK_ATTEMPTS='+str(len(attempts)))
raise SystemExit(0 if result.wasSuccessful() and not attempts else 1)
