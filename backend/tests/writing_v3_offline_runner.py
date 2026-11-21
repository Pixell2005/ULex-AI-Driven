import sys,os,io,json,unittest,traceback,contextlib,tempfile,collections
from pathlib import Path
from unittest.mock import patch
sys.dont_write_bytecode=True
os.environ['PYTHONDONTWRITEBYTECODE']='1'
os.environ['GIT_OPTIONAL_LOCKS']='0'
ROOT=Path(__file__).resolve().parents[2]
os.chdir(ROOT/'backend')  # Same .env/config resolution as the supported backend suite.
sys.path[:0]=[str(ROOT/'backend'),str(ROOT/'backend/tests')]
capture=io.StringIO();issues=[];counts=collections.Counter();executed=[];identities=[]
temporary=tempfile.TemporaryDirectory(prefix='ulex-contract-verification-',ignore_cleanup_errors=True)
TEMP=Path(temporary.name);mapping={}
original_open=Path.open
def safe_open(self,mode='r',*args,**kwargs):
    p=self.absolute()
    if any(c in mode for c in 'wax+'):
        try:relative=p.relative_to(ROOT)
        except ValueError:relative=None
        if relative is not None:
            if relative.parts[0]=='docs' or relative.parts[:2]==('backend','.diagnostics'):
                target=TEMP/relative;target.parent.mkdir(parents=True,exist_ok=True);mapping[str(p)]=target;p=target
            else:raise AssertionError('Repository write blocked during verification')
    elif str(p) in mapping:p=mapping[str(p)]
    return original_open(p,mode,*args,**kwargs)
Path.open=safe_open
with contextlib.redirect_stdout(capture),contextlib.redirect_stderr(capture):
    patch('httpx.HTTPTransport.handle_request',side_effect=AssertionError('External HTTP forbidden')).start()
    patch('httpx.AsyncHTTPTransport.handle_async_request',side_effect=AssertionError('External HTTP forbidden')).start()
    from app.core.config import settings
    from app.core import generation_diagnostics,evaluation_diagnostics,transcription_diagnostics,outbound_transport_diagnostics,speaking_lifecycle_diagnostics
    for module in (generation_diagnostics,evaluation_diagnostics,transcription_diagnostics,outbound_transport_diagnostics,speaking_lifecycle_diagnostics):
        module.OUTPUT=TEMP/'traces'/module.OUTPUT.name
    (TEMP/'traces').mkdir(parents=True,exist_ok=True)
    sensitive=[str(getattr(settings,name)) for name in type(settings).model_fields if any(word in name.upper() for word in ('SECRET','KEY','TOKEN','PASSWORD','URL')) and len(str(getattr(settings,name)))>4]
    def clean(value):
        text=str(value)
        for secret in sorted(sensitive,key=len,reverse=True):text=text.replace(secret,'[REDACTED]')
        return text[:700]
    def record(test,err,kind):
        issues.append({'test':test.id(),'kind':kind,'exception':err[0].__name__,'message':clean(err[1]),'frames':[[Path(f.filename).name,f.lineno,f.name] for f in traceback.extract_tb(err[2])[-4:]]})
    class Result(unittest.TextTestResult):
        def startTest(self,test):
            counts[test.id().split('.')[0]]+=1;identities.append(test.id())
            super().startTest(test)
        def addSuccess(self,test):
            executed.append({'id':test.id(),'status':'PASS'});super().addSuccess(test)
        def addSkip(self,test,reason):
            executed.append({'id':test.id(),'status':'SKIPPED','reason':clean(reason)});super().addSkip(test,reason)
        def addFailure(self,test,err):record(test,err,'failure');super().addFailure(test,err)
        def addError(self,test,err):record(test,err,'error');super().addError(test,err)
        def addSubTest(self,test,subtest,err):
            if err is not None:record(subtest,err,'failure' if issubclass(err[0],test.failureException) else 'error')
            super().addSubTest(test,subtest,err)
    suite=(unittest.defaultTestLoader.loadTestsFromNames(sys.argv[1:]) if len(sys.argv)>1 else unittest.defaultTestLoader.discover(str(ROOT/'backend/tests'),pattern='test*.py'))
    collected=suite.countTestCases()
    result=unittest.TextTestRunner(stream=capture,verbosity=1,resultclass=Result).run(suite)
Path.open=original_open
summary={'unique_test_ids':len(set(identities)),'collected':collected,'run':result.testsRun,'failures':len(result.failures),'errors':len(result.errors),'skipped':len(result.skipped),'module_counts':dict(counts),'issues':issues,'all_test_modules':len(counts),'external_http_blocked':True,'active_source':'CURRENT WORKING TREE','temporary_evidence_files':len(mapping)}
import logging
logging.shutdown()
summary['executed']=executed
summary['seed']=16162026
output='docs/ulex-writing-v3-focused.json' if len(sys.argv)>1 else 'docs/ulex-writing-v3-regression.json'
(ROOT/output).write_text(json.dumps(summary,indent=2)+'\n',encoding='utf-8')
print(json.dumps({k:v for k,v in summary.items() if k!='executed'}),flush=True)
temporary.cleanup()
sys.exit(0 if result.wasSuccessful() else 1)
