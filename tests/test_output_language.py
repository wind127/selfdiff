import json
from time import monotonic, sleep

from selfdiff.analysis.jobs import create_run, get_run
from selfdiff.analysis.pipeline import execute_run
from selfdiff.api.routes_analysis import AnalysisBody
from selfdiff.comparison import save_snapshot
from selfdiff.exports import export_profile
from selfdiff.insights import revise_insight
from test_api import connected
from test_insights import prepared


def test_language_applies_to_both_phases_and_separates_cache(db):
    repo, wid, draft = prepared(db)
    calls = []

    class Provider:
        def complete_json(self, messages, schema):
            body = json.loads(messages[1]['content'])
            english = 'English' in messages[0]['content']
            calls.append((body['phase'], english))
            if english:
                assert 'quote' in messages[0]['content']
                assert '内容用中文' not in messages[0]['content']
                return {'insights': [dict(draft, title='Start small', observation='Two small starts.')]}
            return {'insights': [draft]}

    for language in (None, 'en', 'en'):
        scope = {'workspace_id': wid}
        if language:
            scope['language'] = language
        rid = create_run(repo, scope)
        execute_run(repo, rid, Provider())
        result = get_run(repo, rid)['result']
        assert result['insights'][0]['title'] == ('Start small' if language else draft['title'])
        assert result['insights'][0]['evidence'][0]['quote'] == '我喜欢先做小版本。'
        assert ('finding' in result['summary']) == bool(language)
    assert calls == [('extract', False), ('review', False), ('extract', True), ('review', True), ('review', True)]
    iid = result['insights'][0]['id']
    revise_insight(repo, wid, iid, 'confirmed', '我的原话。', '原始理由', 0)
    save_snapshot(repo, wid, rid)
    zh = export_profile(repo, wid, 'markdown').decode()
    en = export_profile(repo, wid, 'markdown', 'en').decode()
    assert '个人洞察档案' in zh and '本人修订 v1' in zh
    assert 'Personal profile' in en and 'My revision v1' in en and 'Snapshot' in en
    for text in (zh, en):
        assert '> 我喜欢先做小版本。' in text
        assert '我的原话。' in text and '原始理由' in text
    assert json.loads(export_profile(repo, wid, 'json', 'en'))['insights'][0]['user_text'] == '我的原话。'


def test_output_language_api_and_share_card(tmp_path):
    client, app = connected(tmp_path)
    with client:
        wid = client.post('/api/demo').json()['id']
        assert AnalysisBody(scope={'workspace_id': wid}).language == 'zh-CN'
        params = {'workspace_id': wid, 'format': 'markdown'}
        assert '合成示例' in client.get('/api/exports', params=params).text
        en = client.get('/api/exports', params=dict(params, language='en'))
        assert 'Synthetic example' in en.text
        assert '我总想把方案比较完再动手' in en.text
        item = client.get('/api/insights', params={'workspace_id': wid}).json()[0]
        card = {'workspace_id': wid, 'insight_ids': [item['id']], 'text': '原样 <test>'}
        html = client.post('/api/exports/share', json=dict(card, language='en')).text
        assert 'lang="en"' in html and 'Synthetic example' in html
        assert '原样 &lt;test&gt;' in html and item['evidence'][0]['quote'] not in html
        assert 'lang="zh-CN"' in client.post('/api/exports/share', json=card).text
        assert client.get('/api/exports', params=dict(params, language='fr')).status_code == 422
        assert client.post('/api/exports/share', json=dict(card, language='fr')).status_code == 422
        for route in ('runs', 'challenges', 'comparisons'):
            assert client.post('/api/'+route, json={'scope': {'workspace_id': wid}, 'language': 'fr'}).status_code == 422


def test_all_run_modes_keep_scope_and_localize_empty_results(tmp_path):
    client, app = connected(tmp_path)
    app.state.provider_factory = object  # Empty workspaces never need a model call.
    with client:
        wid = client.post('/api/workspaces', json={'name': 'Empty'}).json()['id']
        scope = {'workspace_id': wid}
        periods = {'period_a': {'start': '2026-01-01T00:00:00Z', 'end': '2026-02-01T00:00:00Z'},
                   'period_b': {'start': '2026-02-01T00:00:00Z', 'end': '2026-03-01T00:00:00Z'}}
        for route, options in [('runs', {}), ('challenges', {'claim': '我喜欢做小版本'}), ('comparisons', periods)]:
            response = client.post('/api/'+route, json=dict(options, scope=scope, language='en'))
            rid = response.json()['id']
            deadline = monotonic()+5
            while True:
                run = client.get('/api/runs/'+rid, params=scope).json()
                if run['status'] not in ('queued', 'running') or monotonic() >= deadline:
                    break
                sleep(0.01)
            assert run['status'] == 'insufficient'
            assert run['scope']['language'] == 'en'
            assert run['result']['summary'].isascii()
            if route == 'challenges':
                assert run['scope']['claim'] == options['claim']
