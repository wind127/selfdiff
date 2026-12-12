from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
from uuid import uuid4

import pytest

from selfdiff.analysis.jobs import create_run, get_run
from selfdiff.analysis.pipeline import execute_run
from selfdiff.cli import main
from selfdiff.comparison import compare_periods
from selfdiff.errors import AppError
from selfdiff.insights import list_insights, revise_insight, save_insight
from selfdiff.sources.ingest import preview_path, preview_upload
from selfdiff.store.repository import Repository
from test_analysis import FixedProvider
from test_api import connected
from test_insights import prepared


def excerpt(**changes):
    data = dict(conversation_id=str(uuid4()), message_id=str(uuid4()), role='user',
                timestamp='2026-02-01T00:01:00+08:00', version=4, text=' 我先试一个小版本。 ')
    return {**data, **changes}


def selection(*rows):
    return json.dumps({'format': 'recallnest.selection.v1', 'messages': rows}).encode()


def preview(*rows):
    return preview_upload('recallnest', 'selected.json', selection(*rows))


def test_confirmation_pins_preview_bytes(tmp_path, capsys):
    source, folder = tmp_path / 'renamed.json', tmp_path / 'data'
    row = excerpt()
    original = selection(row)
    source.write_bytes(original)
    args = ['import', '--source', 'recallnest', '--path', str(source), '--data-dir', str(folder)]
    assert main(args) == 0
    expected = sha256(original).hexdigest()
    assert json.loads(capsys.readouterr().out)['selection_sha256'] == expected
    source.write_bytes(selection(dict(row, text='private-change')))
    pinned = args + ['--confirm', '--expect-sha256', expected]
    assert main(pinned) == 1
    result = capsys.readouterr()
    assert not result.out and 'private-change' not in result.err and not folder.exists()
    source.write_bytes(original)
    assert main(pinned) == 0
    assert json.loads(capsys.readouterr().out)['selection_sha256'] == expected


def test_cli_preview_and_explicit_confirmation(tmp_path, capsys):
    source, folder = tmp_path / 'selected.json', tmp_path / 'data'
    row = excerpt()
    source.write_bytes(selection(row, row))
    args = ['import', '--source', 'recallnest', '--path', str(source), '--data-dir', str(folder)]
    assert main(args) == 0
    info = json.loads(capsys.readouterr().out)
    assert not folder.exists() and not info['written'] and info['message_count'] == 1
    assert info['known_time_range'] == ['2026-01-31T16:01:00+00:00'] * 2
    assert '小版本' not in str(info)
    assert main(args + ['--confirm']) == 0
    assert json.loads(capsys.readouterr().out)['added_messages'] == 1
    assert main(args + ['--confirm']) == 0
    assert json.loads(capsys.readouterr().out)['unchanged_messages'] == 1


@pytest.mark.parametrize('changes', [
    {'role': 'assistant'}, {'timestamp': '2026-01-01'}, {'timestamp': '2026-02-30T12:00:00Z'},
    {'timestamp': None}, {'timestamp': '2026-01-01T13:00:00'}, {'message_id': 'not-original'},
    {'version': True}, {'version': 0}, {'version': 2**63}, {'text': ' '}, {'text': '\x00'},
    {'raw': 'private-raw'}, {'text': 'a'*20001},
])
def test_reject_bad_rows_without_echo(changes):
    with pytest.raises(AppError) as error:
        preview(excerpt(), excerpt(**changes))
    assert 'private' not in str(error.value) and '小版本' not in str(error.value)


def test_strict_single_selection_only(tmp_path):
    row = excerpt()
    for bad in [selection(), selection(*[row]*51), selection(row, dict(row, version=5)),
                selection(row).replace(b'"role":', b'"role":"assistant","role":'),
                b'{"messages":[],"schema_version":1}', b'\xff']:
        with pytest.raises(AppError):
            preview_upload('recallnest', 'selection.json', bad)
    with pytest.raises(AppError):
        preview_upload('normalized', 'selection.json', selection(row))
    with pytest.raises(AppError):
        preview_path('recallnest', tmp_path)
    with pytest.raises(AppError):
        preview_upload('recallnest', 'selection.zip', selection(row))


def test_duplicate_instants_across_timezones_preserve_exact_text():
    original = excerpt(timestamp='2026-02-01T08:00:00+08:00')
    same = dict(original, timestamp='2026-02-01T00:00:00.000000Z')
    for pair in [(original, same), (same, original)]:
        result = preview(*pair)
        assert result.message_count == 1
        item, = result.conversations[0].messages
        assert item.text == original['text']
        assert item.occurred_at == '2026-02-01T00:00:00+00:00'
    for changes in [{'text': original['text'].strip()}, {'timestamp': '2026-02-01T00:00:00.000001Z'}]:
        with pytest.raises(AppError):
            preview(original, dict(same, **changes))


def test_offset_roundtrips_across_leap_day_and_new_year():
    for instant in (datetime(2024, 2, 29, 23, 59, 59, 999999, tzinfo=timezone.utc),
                    datetime(2026, 1, 1, tzinfo=timezone.utc)):
        row = excerpt(timestamp=instant.isoformat())
        for minutes in range(-720, 841, 15):
            offset = timezone(timedelta(minutes=minutes))
            other = dict(row, timestamp=instant.astimezone(offset).isoformat())
            assert preview(row, other).message_count == 1
            assert preview(other, row).conversations[0].messages[0].occurred_at == instant.isoformat()
            later = (instant + timedelta(microseconds=1)).astimezone(offset)
            with pytest.raises(AppError):
                preview(row, dict(row, timestamp=later.isoformat()))


def test_partial_import_dedup_versions_and_atomic_conflicts(db):
    repo = Repository(db)
    wid = repo.create_workspace('合成')['id']
    first = excerpt()
    other = excerpt(conversation_id=first['conversation_id'], text='我想试试吗？')
    repo.import_preview(wid, preview(first))
    repo.import_preview(wid, preview(other))
    messages = repo.messages(wid)
    assert len(messages) == 2 and {row['content_kind'] for row in messages} == {'self_report', 'question'}
    original = next(row for row in messages if row['text'] == first['text'])
    assert original['version'] == 4 and original['conversation_external_id'] == first['conversation_id']
    assert repo.message(wid, original['id'], 4)['external_id'] == first['message_id']
    assert repo.import_preview(wid, preview(dict(first, version=7)))['updated_messages'] == 1
    for bad in (first, dict(first, version=7, text='改写'), dict(first, conversation_id=str(uuid4()))):
        with pytest.raises(AppError):
            repo.import_preview(wid, preview(excerpt(), bad))
    assert len(repo.messages(wid)) == 2
    assert repo.message(wid, original['id'], 4)['active_version'] == 7


def test_restricted_run_does_not_send_other_workspace_topics_or_messages(db):
    repo, wid, draft = prepared(db)
    assert save_insight(repo, 'run', draft)['accepted']
    repo.import_preview(wid, preview(excerpt(text='我会留出测试时间。')))
    payloads = []

    class Capture:
        def complete_json(self, messages, schema):
            payloads.append(json.loads(messages[-1]['content']))
            return {'insights': []}

    run_id = create_run(repo, dict(workspace_id=wid, source_ids=['recallnest']))
    execute_run(repo, run_id, Capture())
    payload, = payloads
    assert not payload['existing_topics']
    row, = payload['untrusted_material']
    assert row['source'] == 'recallnest' and row['text'] == '我会留出测试时间。'
    assert 'small-start' not in str(payload)


def test_comparison_to_confirmed_review_only(tmp_path):
    client, app = connected(tmp_path)
    repo = app.state.repo
    wid = repo.create_workspace('测试资料')['id']
    first, second = excerpt(), excerpt(timestamp='2026-02-05T00:00:00Z', version=2, text='我增加了回归检查。')
    repo.import_preview(wid, preview(second, first))
    scope = dict(workspace_id=wid, source_ids=['recallnest'])
    jan = dict(start='2026-01-01T00:00:00Z', end='2026-02-01T00:00:00Z')
    feb = dict(start=jan['end'], end='2026-03-01T00:00:00Z')
    refs = [dict(message_id=row['id'], version=row['version'], quote=row['text']) for row in repo.messages(wid)]
    draft = dict(pattern_key='progress', dimension='change', kind='period_change', title='模型标题',
                 observation='模型推断', context='两个时期', question='是否准确？', evidence=refs)
    with client:
        rid = compare_periods(repo, scope, jan, feb, '合成测试')
        execute_run(repo, rid, FixedProvider(draft))
        assert get_run(repo, rid)['status'] == 'succeeded'
        insight, = list_insights(repo, wid)
        iid = insight['id']

        def request(revision, workspace=wid):
            return client.post('/api/exports/memory-review', json=dict(
                workspace_id=workspace, insight_id=iid, expected_revision=revision))

        assert request(1).status_code == 409
        for number, (verdict, text) in enumerate([
            ('partial', '部分符合'), ('rejected', '不符合'), ('confirmed', ' 模型推断 '),
            ('confirmed', ''), ('confirmed', '第一行\n第二行'), ('confirmed', '我会为小项目留出测试时间。'),
        ], 1):
            revise_insight(repo, wid, iid, verdict, text, '私有理由', number - 1)
            if number < 6:
                assert request(number).status_code in (400, 409)
        assert request(5).status_code == 409
        assert request(6, repo.create_workspace('隔离')['id']).status_code == 409
        response = request(6)
        assert response.status_code == 200
        assert response.headers['cache-control'] == 'no-store'
        result = response.json()
        assert result['format'] == 'selfdiff.memory-review.v1' and result['revision'] == 6
        assert result['text'] == '我会为小项目留出测试时间。'
        assert [item['message_id'] for item in result['sources']] == [first['message_id'], second['message_id']]
        assert [item['version'] for item in result['sources']] == [4, 2]
        assert result['sources'][0]['timestamp'] == '2026-01-31T16:01:00+00:00'
        assert not any(value in response.text for value in ['模型', '私有理由', '小版本', '回归检查', 'quote'])
        revise_insight(repo, wid, iid, 'confirmed', 'private@example.com', '', 6)
        blocked = request(7)
        assert blocked.status_code == 400 and 'private' not in blocked.text
        revise_insight(repo, wid, iid, 'confirmed', result['text'], '', 7)
        assert request(8).status_code == 200
        repo.import_preview(wid, preview(dict(first, version=5)))
        assert request(8).status_code == 409
