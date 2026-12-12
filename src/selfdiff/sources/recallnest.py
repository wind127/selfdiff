"""Read only the versioned, explicit selection format, never a full archive."""
import json
from typing import Literal
from pydantic import Field
from selfdiff.models import ConversationInput, ParseResult, StrictModel
from .common import message


ARCHIVE_ID = r'^[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}$'


class SelectedMessage(StrictModel):
    conversation_id: str = Field(pattern=ARCHIVE_ID)
    message_id: str = Field(pattern=ARCHIVE_ID)
    role: Literal['user']
    version: int = Field(strict=True, ge=1, le=2147483647)
    timestamp: str = Field(pattern=r'^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(\.[0-9]{1,6})?(Z|[+-]([01][0-9]|2[0-3]):[0-5][0-9])$')
    text: str = Field(min_length=1, max_length=20000)


class Selection(StrictModel):
    format: Literal['recallnest.selection.v1']
    messages: list[SelectedMessage] = Field(min_length=1, max_length=50)


def unique_keys(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError
    return result


def parse(filename, text):
    selection = Selection.model_validate(json.loads(text, object_pairs_hook=unique_keys))
    seen, groups = {}, {}
    for row in selection.messages:
        parsed = message(row.message_id, row.role, row.text, row.timestamp)
        if not parsed or not parsed.occurred_at or '\x00' in row.text:
            raise ValueError
        # Compare the same UTC instant that will be stored. Keep the original text byte-for-byte.
        canonical = row.model_copy(update={'timestamp': parsed.occurred_at})
        if row.message_id in seen:
            if seen[row.message_id] != canonical:
                raise ValueError
            continue
        seen[row.message_id] = canonical
        row.text.encode('utf-8')
        parsed.text = row.text
        parsed.source_version = row.version
        groups.setdefault(row.conversation_id, []).append(parsed)
    return ParseResult(conversations=[
        ConversationInput(external_id=cid, title=f'RecallNest · 手选摘录 {cid[:8]}', source='recallnest',
                          messages=sorted(messages, key=lambda item: item.occurred_at))
        for cid, messages in groups.items()
    ])
