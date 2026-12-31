"""An optional ID must not turn independent messages into revisions of one row."""
import json
from contextlib import contextmanager
from io import BytesIO
from zipfile import ZipFile

import pytest

from selfdiff.errors import AppError
from selfdiff.sources.ingest import preview_upload
from selfdiff.store.repository import Repository


def encode(data):
    return json.dumps(data).encode()


def transcript(source, ids):
    texts = ['first', 'next', 'last']
    if source == 'normalized':
        return encode([{'id': 'demo', 'messages': [
            {'id': mid, 'role': 'user', 'content': text} for mid, text in zip(ids, texts)]}])
    if source == 'claude-web':
        return encode([{'uuid': 'demo', 'chat_messages': [
            {'uuid': mid, 'sender': 'human', 'text': text} for mid, text in zip(ids, texts)]}])
    rows = []
    for mid, text in zip(ids, texts):
        if source == 'codex':
            rows.append({'type': 'response_item', 'payload': {
                'type': 'message', 'id': mid, 'role': 'user', 'content': text}})
        elif source == 'events':
            rows.append({'type': 'event_msg', 'payload': {
                'type': 'user_message', 'id': mid, 'message': text}})
        else:
            rows.append({'type': 'user', 'uuid': mid, 'message': {'role': 'user', 'content': text}})
    return b'\n'.join(map(encode, rows))


@pytest.mark.parametrize('source', ['codex', 'events', 'normalized', 'claude-web', 'claude-code', 'workbuddy'])
def test_empty_ids_use_the_same_stable_fallback_as_absent_ids(db, source):
    repo = Repository(db)
    wid = repo.create_workspace('w')['id']
    data = transcript(source, [None, None, '  '])
    preview = preview_upload('codex' if source == 'events' else source, 'log.json', data)
    assert [m.external_id for m in preview.conversations[0].messages] == ['0', '1', '2']
    assert repo.import_preview(wid, preview)['added_messages'] == 3
    first = repo.messages(wid)
    assert {m['text'] for m in first} == {'first', 'next', 'last'}
    version = repo.workspace(wid)['data_version']
    assert repo.import_preview(wid, preview)['unchanged_messages'] == 3
    assert repo.messages(wid) == first
    assert repo.workspace(wid)['data_version'] == version


def test_explicit_zero_is_an_id_and_conflicting_message_ids_stop_preview():
    preview = preview_upload('normalized', 'log.json', transcript('normalized', [5, 0, None]))
    assert [m.external_id for m in preview.conversations[0].messages] == ['5', '0', '2']
    for ids in (['same', 'same', None], ['1', None, None]):
        with pytest.raises(AppError):
            preview_upload('normalized', 'log.json', transcript('normalized', ids))


def test_codex_without_a_session_id_keeps_the_filename_and_preferred_track():
    meta = encode({'type': 'session_meta', 'payload': {'id': None}})
    rows = [meta, transcript('events', [None]), transcript('codex', [None, None])]
    preview = preview_upload('codex', 'demo.jsonl', b'\n'.join(rows))
    assert preview.conversations[0].external_id == 'demo'
    assert [(m.external_id, m.text) for m in preview.conversations[0].messages] == [
        ('2', 'first'), ('3', 'next')]


def test_exact_replay_is_deduplicated_but_conflicting_replay_is_rejected():
    row = transcript('claude-code', ['same'])
    preview = preview_upload('claude-code', 'demo.jsonl', row + b'\n' + row)
    assert preview.message_count == 1
    with pytest.raises(AppError):
        preview_upload('claude-code', 'demo.jsonl', transcript('claude-code', ['same', 'same']))


def branch(parent='root'):
    def node(link, text):
        return {'parent': link, 'message': {'author': {'role': 'user'}, 'content': {'parts': [text]}}}
    return {'id': 'tree', 'current_node': 'tip', 'mapping': {
        'root': node(None, 'one'), 'tip': node(parent, 'two')}}


@pytest.mark.parametrize('source', ['chatgpt', 'claude-web'])
def test_anonymous_complete_snapshots_cannot_replace_one_another(source):
    item = branch() if source == 'chatgpt' else json.loads(transcript(source, ['m']))[0]
    item.pop('id' if source == 'chatgpt' else 'uuid')
    with pytest.raises(AppError):
        preview_upload(source, 'conversations.json', encode([item, item]))


def test_missing_branch_link_cannot_discard_a_saved_ancestor(db):
    repo = Repository(db)
    wid = repo.create_workspace('w')['id']
    saved = preview_upload('chatgpt', 'conversations.json', encode([branch()]))
    repo.import_preview(wid, saved)
    messages = repo.messages(wid)
    version = repo.workspace(wid)['data_version']
    for broken in (branch('missing'), dict(branch(), current_node='missing')):
        with pytest.raises(AppError):
            preview_upload('chatgpt', 'conversations.json', encode([broken]))
    assert repo.messages(wid) == messages
    assert repo.workspace(wid)['data_version'] == version


def test_a_zip_cannot_silently_choose_between_two_snapshots():
    archive = BytesIO()
    with ZipFile(archive, 'w') as z:
        z.writestr('first/conversations.json', encode([branch()]))
        z.writestr('next/conversations.json', encode([dict(branch(), current_node='root')]))
    with pytest.raises(AppError):
        preview_upload('chatgpt', 'archive.zip', archive.getvalue())


@pytest.mark.parametrize('source', ['normalized', 'claude-web'])
def test_reimport_batches_lookups_and_writes_only_the_import_record(db, monkeypatch, source):
    repo = Repository(db)
    wid = repo.create_workspace('w')['id']
    if source == 'normalized':
        item = {'id': 'sample', 'messages': [
            {'id': n, 'role': 'user', 'content': str(n)} for n in range(1100)]}
    else:
        item = {'uuid': 'sample', 'chat_messages': [
            {'uuid': n, 'sender': 'human', 'text': str(n)} for n in range(1100)]}
    preview = preview_upload(source, 'conversations.json', encode([item]))
    assert repo.import_preview(wid, preview)['added_messages'] == 1100
    transaction = db.transaction
    selects, changes = [], []

    @contextmanager
    def measured():
        with transaction() as connection:
            connection.set_trace_callback(lambda sql: selects.append(1) if sql.startswith('SELECT') else None)
            yield connection
            changes.append(connection.total_changes)

    with monkeypatch.context() as context:
        context.setattr(db, 'transaction', measured)
        assert repo.import_preview(wid, preview)['unchanged_messages'] == 1100
    assert sum(changes) == 1
    assert len(selects) < 20
    with db.transaction() as connection:
        assert connection.execute('SELECT count(*) FROM import_runs').fetchone()[0] == 2


def test_switching_back_restores_the_original_row_and_keeps_its_version(db):
    repo = Repository(db)
    wid = repo.create_workspace('w')['id']
    full = preview_upload('chatgpt', 'conversations.json', encode([branch()]))
    root = preview_upload('chatgpt', 'conversations.json', encode([dict(branch(), current_node='root')]))
    repo.import_preview(wid, full)
    original = repo.messages(wid)
    repo.import_preview(wid, root)
    assert [m['text'] for m in repo.messages(wid)] == ['one']
    assert repo.workspace(wid)['data_version'] == 2
    repo.import_preview(wid, full)
    assert repo.messages(wid) == original
    assert repo.workspace(wid)['data_version'] == 3


def test_preview_merges_identical_replays_and_disjoint_parts_without_hiding_conflicts():
    def part(key, text):
        return {'id': 'sample', 'messages': [{'id': key, 'role': 'user', 'content': text}]}

    items = [part('a', 'one'), part('a', 'one'), part('b', 'two')]
    preview = preview_upload('normalized', 'log.json', encode(items))
    assert preview.public()['conversation_count'] == 1
    assert [m.text for m in preview.conversations[0].messages] == ['one', 'two']
    with pytest.raises(AppError):
        preview_upload('normalized', 'log.json', encode([*items, part('a', 'changed')]))


@pytest.mark.parametrize('timestamp', [None, '2026-01-01T00:00:00Z'])
def test_tied_messages_keep_import_order_across_pages_and_edits(db, monkeypatch, timestamp):
    repo = Repository(db)
    wid = repo.create_workspace('w')['id']
    # Force IDs to sort in the opposite order of the imported messages.
    ids = iter(f'row-{n}' for n in range(99, 80, -1))
    monkeypatch.setattr('selfdiff.store.repository.uid', lambda: next(ids))
    items = json.loads(transcript('normalized', [None, None, None]))
    for message in items[0]['messages']:
        message['timestamp'] = timestamp
    repo.import_preview(wid, preview_upload('normalized', 'log.json', encode(items)))
    pages = [repo.messages(wid, limit=1, cursor=i)[0] for i in range(3)]
    assert [m['text'] for m in pages] == ['first', 'next', 'last']
    items[0]['messages'][1]['content'] = 'edited'
    result = repo.import_preview(wid, preview_upload('normalized', 'log.json', encode(items)))
    assert result['updated_messages'] == 1 and result['unchanged_messages'] == 2
    assert [m['text'] for m in repo.messages(wid)] == ['first', 'edited', 'last']
    assert repo.message(wid, pages[1]['id'], 1)['text'] == 'next'
