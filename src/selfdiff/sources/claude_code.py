import json
from pathlib import Path
from selfdiff.models import ConversationInput, ParseResult
from .common import add_message, message, source_id


def parse(filename, text, source='claude-code'):
    groups = {}
    for i, line in enumerate(text.splitlines()):
        if not line.strip():
            continue
        row = json.loads(line)
        if row.get('type') not in ('user', 'assistant', 'message') or row.get('isMeta') or row.get('isCompactSummary'):
            continue
        p = row.get('message', row)
        mid = source_id(row.get('uuid'), row.get('id'), i)
        sid = source_id(row.get('sessionId'), row.get('session_id'), Path(filename).stem)
        m = message(mid, p.get('role', row.get('type')), p.get('content'), row.get('timestamp'), row.get('parentUuid'))
        if m:
            add_message(groups.setdefault(sid, {}), m)
    return ParseResult(conversations=[
        ConversationInput(external_id=sid, title=f'{source} · {sid[:8]}', source=source,
                          messages=list(msgs.values())) for sid, msgs in groups.items()
    ], warnings=[] if groups else ['未识别到文本消息；未知记录未纳入。'])
