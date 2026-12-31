from datetime import datetime, timezone
import re
from selfdiff.errors import AppError
from selfdiff.models import MessageInput


def source_id(*candidates):
    """Keep explicit IDs, including zero. Null and blank fields behave like absent ones."""
    for value in candidates:
        if value is None or (isinstance(value, str) and not value.strip()):
            continue
        if type(value) not in (str, int):
            raise AppError('format', '会话和消息标识必须是字符串或整数。')
        return str(value)
    raise AppError('format', '导出记录缺少会话标识，无法安全替换会话。')


def add_message(by_id, msg):
    if by_id.setdefault(msg.external_id, msg) != msg:
        raise AppError('format', '同一会话中有内容不同的同标识消息，请检查消息标识或分开预览。')


def timestamp(value):
    try:
        if isinstance(value, (float, int)):
            dt = datetime.fromtimestamp(value, timezone.utc)
        elif isinstance(value, str) and value:
            dt = datetime.fromisoformat(value.replace('Z', '+00:00'))
            if dt.tzinfo is None:
                return None
        else:
            return None
        return dt.astimezone(timezone.utc).isoformat()
    except (ValueError, TypeError, OverflowError, OSError):
        return None


def text_content(content):
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return '\n'.join(text_content(x) for x in content if isinstance(x, (str, dict)))
    if isinstance(content, dict):
        if content.get('type') in ('tool_result', 'tool_use', 'image', 'image_url'):
            return ''
        return str(content.get('text', ''))
    return ''


def message(mid, role, content, time=None, parent=None):
    text = text_content(content).strip()
    if not text:
        return None
    role = {'human': 'user', 'gpt': 'assistant'}.get(role, role)
    if role not in ('user', 'assistant', 'system', 'tool'):
        role = 'unknown'
    kind = 'uncertain'
    if role != 'user':
        kind = 'tool' if role == 'tool' else 'assistant'
    elif re.search(r'```|^>|<environment_context>|<user_instructions>|<system|<developer|AGENTS\.md', text, re.M):
        kind = 'quoted'
    elif re.search(r'假设|如果我是|扮演|role.?play|pretend', text, re.I):
        kind = 'hypothetical'
    elif re.search(r'[？?]', text):
        kind = 'question'
    elif re.match(r'(我|最近我|今天我|I\b|My\b)', text, re.I):
        kind = 'self_report'
    return MessageInput(external_id=str(mid), role=role, text=text, occurred_at=timestamp(time), content_kind=kind, parent_id=parent)
