"""Use only in-memory requests to the test app and synthetic imports."""
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier, Event

import pytest

from selfdiff.api import routes_library
from test_api import connected
from test_repository import sample


def preview(client, wid):
    return client.post('/api/imports/preview', content=sample(),
                       params={'workspace_id': wid, 'source': 'normalized', 'filename': 'one.json'})


def confirm(client, wid, pid):
    return client.post(f'/api/imports/{pid}/confirm', json={'workspace_id': wid})


def seed(client, repo):
    wid = repo.create_workspace('first')['id']
    pid = preview(client, wid).json()['preview_id']
    assert confirm(client, wid, pid).status_code == 200
    cid = repo.conversations(wid)[0]['id']
    return wid, cid


def test_delete_expires_only_previews_in_the_affected_workspace(tmp_path):
    client, app = connected(tmp_path)
    with client:
        repo = app.state.repo
        wid, cid = seed(client, repo)
        other = repo.create_workspace('other')['id']
        first = preview(client, wid).json()['preview_id']
        second = preview(client, other).json()['preview_id']
        assert client.delete(f'/api/conversations/{cid}', params={'workspace_id': wid}).status_code == 200
        assert confirm(client, wid, first).status_code == 404
        assert confirm(client, other, second).status_code == 200
        assert repo.messages(wid) == []
        assert len(repo.messages(other)) == 1


@pytest.mark.parametrize('kind', ['upload', 'path'])
def test_old_preview_finishing_after_a_delete_cannot_restore_data(tmp_path, monkeypatch, kind):
    client, app = connected(tmp_path)
    started, resume = Event(), Event()
    target = 'preview_upload' if kind == 'upload' else 'preview_path'
    original = getattr(routes_library, target)

    def delayed(*args):
        result = original(*args)
        started.set()
        assert resume.wait(10)
        return result

    with client, ThreadPoolExecutor(max_workers=1) as worker:
        repo = app.state.repo
        wid, cid = seed(client, repo)
        monkeypatch.setattr(routes_library, target, delayed)
        if kind == 'upload':
            pending = worker.submit(preview, client, wid)
        else:
            path = tmp_path / 'sample.json'
            path.write_bytes(sample())
            pending = worker.submit(client.post, '/api/imports/path-preview', json={
                'workspace_id': wid, 'source': 'normalized', 'path': str(path)})
        try:
            assert started.wait(10)
            assert client.delete(f'/api/conversations/{cid}', params={'workspace_id': wid}).status_code == 200
        finally:
            resume.set()
        response = pending.result(timeout=10)
        assert response.status_code == 409
        assert 'preview_id' not in response.json()
        assert repo.messages(wid) == []
        assert not app.state.previews
        fresh = preview(client, wid).json()['preview_id']
        assert confirm(client, wid, fresh).status_code == 200


def test_failed_delete_does_not_drop_a_pending_import(tmp_path):
    client, app = connected(tmp_path)
    with client:
        wid = app.state.repo.create_workspace('first')['id']
        pid = preview(client, wid).json()['preview_id']
        assert client.delete('/api/conversations/missing', params={'workspace_id': wid}).status_code == 404
        assert confirm(client, wid, pid).status_code == 200


def test_two_confirmations_can_only_consume_a_preview_once(tmp_path):
    client, app = connected(tmp_path)
    with client, ThreadPoolExecutor(max_workers=2) as workers:
        repo = app.state.repo
        wid = repo.create_workspace('first')['id']
        pid = preview(client, wid).json()['preview_id']
        ready = Barrier(2)

        def submit():
            ready.wait(timeout=10)
            return confirm(client, wid, pid).status_code

        requests = [workers.submit(submit) for _ in range(2)]
        assert sorted(f.result(timeout=10) for f in requests) == [200, 404]
        with repo.db.transaction() as c:
            assert c.execute('SELECT count(*) FROM import_runs').fetchone()[0] == 1
