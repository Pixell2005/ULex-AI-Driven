"""Remove only explicit lifecycle plumbing for historical AST checks."""
def without_lifecycle(name,text):
    if name.endswith('speaking_state.py'):
        return text.replace('    from app.services.speaking_lifecycle import require_active\n    require_active(row)\n','')
    if name.endswith('transcribe.py'):
        return (text.replace("{**(row.get('answers') or {}), speaking.KEY: item}",'{speaking.KEY: item}')
            .replace('                from app.services.speaking_lifecycle import FILTER as lifecycle_filter\n','')
            .replace('speaking.FILTER: expected,lifecycle_filter:None','speaking.FILTER: expected'))
    return text
