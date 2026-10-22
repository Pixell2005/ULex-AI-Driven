"""Historical hash adapter: accept only the exact diagnostic wrapper AST."""
import ast
from generate_back_test_support import without_generate_back
from tts_provider_test_support import without_tts_provider
from speaking_quote_test_support import without_speaking_quote
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
NAME='backend/app/services/supabase_service.py'
BEFORE=ROOT/'docs/outbound-transport-before-supabase_service.py.txt'


def without_outbound(name,data):
    data=without_speaking_quote(name,data)
    data=without_tts_provider(name,data)
    data=without_generate_back(name,data)
    if name.replace('\\','/')!=NAME:return data
    tree=ast.parse(data.decode('utf-8'))
    expected_import=ast.parse('from app.core import outbound_transport_diagnostics as outbound').body[0]
    tree.body=[node for node in tree.body if ast.dump(node)!=ast.dump(expected_import)]
    operations={'supabase_get_one':'SUPABASE_METADATA','supabase_download_object':'SUPABASE_STORAGE_DOWNLOAD'}
    for function in tree.body:
        if not isinstance(function,ast.FunctionDef) or function.name not in operations:continue
        for index,node in enumerate(function.body):
            if not isinstance(node,ast.With):continue
            call=node.items[0].context_expr
            if not (isinstance(call,ast.Call) and isinstance(call.func,ast.Attribute) and isinstance(call.func.value,ast.Name) and call.func.value.id=='outbound'):continue
            expected=ast.parse("with outbound.span('"+operations[function.name]+"') as transport_event:\n pass").body[0]
            assert len(node.items)==1 and ast.dump(node.items[0])==ast.dump(expected.items[0])
            assert len(node.body)==1 and isinstance(node.body[0],ast.With)
            inner=node.body[0]
            mark=ast.parse('transport_event.response(response.status_code)').body[0]
            assert ast.dump(inner.body[-1])==ast.dump(mark)
            inner.body.pop();function.body[index]=inner
    original=BEFORE.read_bytes()
    assert ast.dump(tree)==ast.dump(ast.parse(original.decode('utf-8'))),'Unexpected Supabase change beyond diagnostics'
    return original
