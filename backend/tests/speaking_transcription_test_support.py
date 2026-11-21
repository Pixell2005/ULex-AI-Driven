"""Synthetic fixture builders and narrow historical-checkpoint normalization."""
import ast
import copy
from fractions import Fraction
import hashlib
from io import BytesIO
import json
from pathlib import Path
import subprocess

ROOT=Path(__file__).resolve().parents[2]
FILES={'backend/app/services/speaking_media.py','backend/app/services/speaking_stt.py','backend/app/routes/transcribe.py'}


def before_media(name,data):
    from speaking_visible_test_support import before_visible
    data=before_visible(name,data)
    if name not in FILES:return data
    raw=subprocess.check_output(['git','show','9e4d020:'+name],cwd=ROOT)
    baseline=json.loads((ROOT/'docs/speaking-s3-baseline.json').read_text(encoding='utf-8-sig'))['files']
    digest=next((v for k,v in baseline.items() if k.replace('\\','/')==name),None)
    lf=raw.replace(b'\r\n',b'\n')
    for value in [raw,lf,lf.replace(b'\n',b'\r\n'),lf.rstrip(b'\r\n')+b'\r\n']:
        if not digest or hashlib.sha256(value).hexdigest().upper()==digest:return value
    raise AssertionError(name)


def without_observations(node):
    class Remove(ast.NodeTransformer):
        def visit_Expr(self,node):
            if isinstance(node.value,ast.Call) and isinstance(node.value.func,ast.Attribute) and isinstance(node.value.func.value,ast.Name) and node.value.func.value.id=='diagnostics' and node.value.func.attr=='observe':return None
            return self.generic_visit(node)
        def visit_AsyncFunctionDef(self,node):
            node=self.generic_visit(node)
            node.decorator_list=[d for d in node.decorator_list if not (isinstance(d,ast.Attribute) and isinstance(d.value,ast.Name) and d.value.id=='diagnostics' and d.attr=='traced')]
            return node
    return Remove().visit(copy.deepcopy(node))


def webm(seconds=3,gap=0,cluster_ms=1000):
    import av
    output=BytesIO();rate=48000
    with av.open(output,mode='w',format='webm',options={'live':'1','cluster_time_limit':str(cluster_ms)}) as container:
        stream=container.add_stream('libopus',rate=rate);stream.layout='mono'
        for offset in range(0,int(seconds*rate),960):
            frame=av.AudioFrame(format='s16',layout='mono',samples=960)
            frame.planes[0].update(b'\x10\x00'*960);frame.sample_rate=rate
            frame.pts=offset+(int(gap*rate) if offset>=rate else 0);frame.time_base=Fraction(1,rate)
            for packet in stream.encode(frame):container.mux(packet)
        for packet in stream.encode(None):container.mux(packet)
    # Live muxing can still emit a SeekHead. Remove index metadata structurally
    # so these fixtures explicitly exercise browser-like index-free decoding.
    body=output.getvalue();result=bytearray();start=0
    while start<len(body):
        tag,pos,_,_=vint(body,start,True);size,content,width,unknown=vint(body,pos)
        end=len(body) if unknown else content+size
        if tag==0x18538067:
            payload=bytearray();child=content
            while child<end:
                sub,p,_,_=vint(body,child,True);length,q,_,_=vint(body,p)
                stop=q+length
                if sub not in {0x114D9B74,0x1C53BB6B}:payload.extend(body[child:stop])
                child=stop
            result.extend(body[start:pos]);result.extend(body[pos:content] if unknown else ((1<<(7*width))|len(payload)).to_bytes(width,'big'));result.extend(payload)
        else:result.extend(body[start:end])
        start=end
    return bytes(result)


def vint(body,pos,identifier=False):
    width=1
    while not body[pos] & (1<<(8-width)):width+=1
    value=int.from_bytes(body[pos:pos+width],'big')
    if identifier:return value,pos+width,width,False
    value&=(1<<(7*width))-1
    return value,pos+width,width,value==(1<<(7*width))-1


def clusters(body,mode='all'):
    changed=bytearray(body);positions=[];tags=set()
    def walk(start,end):
        while start<end:
            tag,pos,_,_=vint(body,start,True);size,content,width,unknown=vint(body,pos)
            stop=end if unknown else content+size;tags.add(tag)
            if tag==0x18538067:walk(content,stop)
            if tag==0x1F43B675:
                positions.append(pos)
                if mode=='all' or mode=='mixed' and len(positions)%2:
                    changed[pos:content]=((1<<(7*width+1))-1).to_bytes(width,'big')
            start=stop
    walk(0,len(body))
    return bytes(changed),len(positions),tags


def element(tag,payload=b'',unknown=False):
    raw=tag.to_bytes((tag.bit_length()+7)//8,'big')
    if unknown:return raw+b'\xff'+payload
    count=len(payload);width=next(w for w in range(1,9) if count<(1<<(7*w))-1)
    return raw+((1<<(7*width))|count).to_bytes(width,'big')+payload
