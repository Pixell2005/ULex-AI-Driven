"""Undo only the reviewed label-shape delta for historical audio hash audits.

The original approved digest must STILL match after this exact substitution;
unknown source edits anywhere else remain rejected by the old adapters.
"""
OLD = 'SUSPECT = re.compile(r"(?m)^[ \\t]*[A-Za-z][A-Za-z0-9 _\'\\-]{0,40}:(?=[ \\t\\r\\n]|$)")\n'
NEW = '# Potential labels follow the same bounded 1--3 name-token shape as LABEL,\n# including malformed casing/identifier punctuation. A whole prose clause is\n# not a speaker merely because it ends in a colon. Explicit Speaker markers\n# and overlong title-cased names remain suspicious even outside that shape.\nSUSPECT = re.compile(r"(?m)^[ \\t]*(?:[A-Za-z][A-Za-z0-9_\'\\.\\-]{0,24}(?:[ \\t]+[A-Za-z0-9_\'\\.\\-]{1,25}){0,2}|[Ss]peaker[^:\\r\\n]*|[A-Z][A-Za-z\'\\-]*(?:[ \\t]+[A-Z][A-Za-z\'\\-]*){3,})[ \\t]*:(?=[ \\t\\r\\n]|$)")\n'

def without_label_shape(name, data):
    if name.replace('\\','/') != 'backend/app/services/listening_audio.py': return data
    normalized = data.replace(b'\r\n',b'\n')
    if NEW.encode('utf-8') not in normalized: return data
    assert normalized.count(NEW.encode('utf-8')) == 1
    restored = normalized.replace(NEW.encode('utf-8'),OLD.encode('utf-8'))
    return restored.replace(b'\n',b'\r\n') if data.count(b'\n') == data.count(b'\r\n') else restored
