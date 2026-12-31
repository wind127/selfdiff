import json
import time
import uuid
from hashlib import sha256
from threading import Lock
from selfdiff.errors import AppError
from selfdiff.sources.ingest import preview_path


def uid():
    return uuid.uuid4().hex


def encoded(value):
    return json.dumps(value, ensure_ascii=False, separators=(',', ':'))


def import_version(source, message, old, digest):
    if source != 'recallnest':
        if old and old['digest'] == digest:
            return None
        return old['active_version'] + 1 if old else 1
    version = message.source_version
    if version is None or (old and version < old['active_version']):
        raise AppError('source_version', 'RecallNest 版本缺失或已过期，请重新选取。', 409)
    if old and version == old['active_version']:
        if old['digest'] != digest:
            raise AppError('source_version', '同一 RecallNest 版本的内容或时间冲突。', 409)
        return None
    return version


def _message_states(conn, existing_cid, messages):
    """Read just the requested IDs, in batches below SQLite's legacy parameter limit."""
    if not existing_cid:
        for message in messages:
            yield message, None
        return
    for start in range(0, len(messages), 500):
        batch = messages[start:start + 500]
        placeholders = ','.join('?' for _ in batch)
        rows = conn.execute(
            'SELECT m.id,m.external_id,m.active,m.active_version,v.digest FROM messages m '
            'JOIN message_versions v ON v.message_id=m.id AND v.version=m.active_version '
            f'WHERE m.conversation_id=? AND m.external_id IN ({placeholders})',
            (existing_cid, *(m.external_id for m in batch)),
        )
        by_id = {row['external_id']: row for row in rows}
        for message in batch:
            yield message, by_id.get(message.external_id)


def validate_selection_origins(conn, wid, conversations):
    origins = {message.external_id: item.external_id for item in conversations for message in item.messages}
    if not origins:
        return
    placeholders = ','.join('?' for _ in origins)
    rows = conn.execute(
        'SELECT m.external_id AS mid, c.external_id AS cid FROM messages m '
        'JOIN conversations c ON c.id=m.conversation_id '
        f'WHERE m.workspace_id=? AND c.source=? AND m.external_id IN ({placeholders})',
        (wid, 'recallnest', *origins),
    )
    if any(origins[row['mid']] != row['cid'] for row in rows):
        raise AppError('source_conflict', 'RecallNest 消息的来源会话冲突。', 409)


class Repository:
    def __init__(self, database):
        self.db = database
        # Serialize confirmation with deletion, leaving file parsing outside the lock.
        self.preview_lock = Lock()
        self.preview_generations = {}

    def create_workspace(self, name, demo=False):
        wid = uid()
        with self.db.transaction() as c:
            c.execute('INSERT INTO workspaces(id,name,demo) VALUES(?,?,?)', (wid, name[:120], demo))
        return self.workspace(wid)

    def workspaces(self):
        with self.db.transaction() as c:
            return [dict(r) for r in c.execute('SELECT * FROM workspaces ORDER BY created_at,id')]

    def workspace(self, wid):
        with self.db.transaction() as c:
            row = c.execute('SELECT * FROM workspaces WHERE id=?', (wid,)).fetchone()
            if not row:
                raise AppError('not_found', '资料空间不存在。', 404)
            return dict(row)

    def import_preview(self, wid, preview, *, allow_demo_seed=False):
        if self.workspace(wid)['demo'] and not allow_demo_seed:
            raise AppError('demo_isolation', '示例空间不能导入个人资料，请返回开始页选择“导入我的会话”。', 409)
        if time.time() - preview.created_at > 1800:
            raise AppError('expired', '预览已过期，请重新选择资料。')
        if preview.path and preview_path(preview.source, preview.path).input_hash != preview.input_hash:
            raise AppError('changed', '资料在预览后发生变化，请重新预览。', 409)
        summary = dict(added_conversations=0, added_messages=0, updated_messages=0, unchanged_messages=0, warnings=preview.warnings)
        with self.db.transaction() as c:
            membership_changed = False
            if preview.source == 'recallnest':
                validate_selection_origins(c, wid, preview.conversations)
            for item in preview.conversations:
                row = c.execute('SELECT id,title,branch_id FROM conversations WHERE workspace_id=? AND source=? AND external_id=?', (wid, item.source, item.external_id)).fetchone()
                cid = row['id'] if row else uid()
                if not row:
                    c.execute('INSERT INTO conversations(id,workspace_id,source,external_id,title,branch_id) VALUES(?,?,?,?,?,?)', (cid, wid, item.source, item.external_id, item.title, item.branch_id))
                    summary['added_conversations'] += 1
                elif row['title'] != item.title or row['branch_id'] != item.branch_id:
                    c.execute('UPDATE conversations SET title=?,branch_id=? WHERE id=?', (item.title, item.branch_id, cid))
                if row and item.complete_snapshot:
                    incoming = {m.external_id for m in item.messages}
                    active = c.execute('SELECT id,external_id FROM messages WHERE conversation_id=? AND active=1', (cid,))
                    removed = [(r['id'],) for r in active if r['external_id'] not in incoming]
                    if removed:
                        c.executemany('UPDATE messages SET active=0 WHERE id=?', removed)
                        membership_changed = True
                for m, old in _message_states(c, cid if row else None, item.messages):
                    digest = sha256(encoded([m.text, m.role, m.content_kind, m.occurred_at]).encode()).hexdigest()
                    version = import_version(item.source, m, old, digest)
                    if version is None:
                        if not old['active']:
                            c.execute('UPDATE messages SET active=1 WHERE id=?', (old['id'],))
                            membership_changed = True
                        summary['unchanged_messages'] += 1
                        continue
                    mid = old['id'] if old else uid()
                    if old:
                        c.execute('UPDATE messages SET active=1,active_version=?,role=?,content_kind=?,occurred_at=? WHERE id=?', (version, m.role, m.content_kind, m.occurred_at, mid))
                        summary['updated_messages'] += 1
                    else:
                        c.execute('INSERT INTO messages(id,workspace_id,conversation_id,external_id,role,content_kind,occurred_at,active_version) VALUES(?,?,?,?,?,?,?,?)', (mid, wid, cid, m.external_id, m.role, m.content_kind, m.occurred_at, version))
                        summary['added_messages'] += 1
                    c.execute('INSERT INTO message_versions(message_id,workspace_id,version,text,digest,role,content_kind,occurred_at) VALUES(?,?,?,?,?,?,?,?)', (mid, wid, version, m.text, digest, m.role, m.content_kind, m.occurred_at))
            if summary['added_messages'] or summary['updated_messages'] or membership_changed:
                c.execute('UPDATE workspaces SET data_version=data_version+1 WHERE id=?', (wid,))
                # Historical versions remain readable; current profiles must not rely on removed branches or replaced versions.
                c.execute("UPDATE insights SET invalidated=1 WHERE workspace_id=? AND id IN (SELECT e.insight_id FROM evidence e JOIN messages m ON m.id=e.message_id WHERE m.active=0 OR e.version!=m.active_version)", (wid,))
            c.execute('INSERT INTO import_runs(id,workspace_id,summary) VALUES(?,?,?)', (uid(), wid, encoded(summary)))
        return summary

    def conversations(self, wid):
        self.workspace(wid)
        with self.db.transaction() as c:
            return [dict(r) for r in c.execute('SELECT c.*,count(m.id) message_count,min(m.occurred_at) first_at,max(m.occurred_at) last_at FROM conversations c LEFT JOIN messages m ON m.conversation_id=c.id AND m.active=1 WHERE c.workspace_id=? GROUP BY c.id ORDER BY last_at DESC,c.id', (wid,))]

    def messages(self, wid, query='', cursor=0, limit=1000, conversation_id=None, scope=None):
        self.workspace(wid)
        sql = 'SELECT m.id,m.conversation_id,m.role,m.content_kind,m.occurred_at,m.active_version version,v.text,c.source,c.title,c.external_id conversation_external_id,c.branch_id FROM messages m JOIN message_versions v ON v.message_id=m.id AND v.version=m.active_version JOIN conversations c ON c.id=m.conversation_id WHERE m.workspace_id=? AND m.active=1'
        args = [wid]
        if query:
            sql += ' AND instr(lower(v.text),lower(?))>0'
            args.append(query)
        if conversation_id:
            sql += ' AND m.conversation_id=?'
            args.append(conversation_id)
        if scope:
            for key, op in [('start', '>='), ('end', '<')]:
                if scope.get(key):
                    sql += f' AND m.occurred_at {op} ?'
                    args.append(scope[key])
            if scope.get('source_ids'):
                sql += ' AND c.source IN ('+','.join('?' for _ in scope['source_ids'])+')'
                args.extend(scope['source_ids'])
        # UUIDs are random. Use insertion order to break timestamp ties, including undated rows.
        sql += ' ORDER BY m.occurred_at,m.rowid LIMIT ? OFFSET ?'
        args.extend([min(max(int(limit), 1), 100000), max(int(cursor), 0)])
        with self.db.transaction() as c:
            return [dict(r) for r in c.execute(sql, args)]

    def message(self, wid, mid, version):
        with self.db.transaction() as c:
            row = c.execute('SELECT m.*,v.text,v.version,v.role version_role,v.content_kind version_kind,v.occurred_at version_time,c.source,c.title,c.branch_id,c.external_id conversation_external_id FROM messages m JOIN message_versions v ON v.message_id=m.id JOIN conversations c ON c.id=m.conversation_id WHERE m.workspace_id=? AND m.id=? AND v.version=?', (wid, mid, version)).fetchone()
            if not row:
                return None
            result = dict(row)
            result.update(role=result.pop('version_role'), content_kind=result.pop('version_kind'), occurred_at=result.pop('version_time'))
            return result

    def delete_conversation(self, wid, cid):
        with self.db.transaction() as c:
            if not c.execute('SELECT id FROM conversations WHERE workspace_id=? AND id=?', (wid, cid)).fetchone():
                raise AppError('not_found', '会话不存在。', 404)
            # Conservatively invalidate the entire workspace's derived content.
            c.execute('DELETE FROM insight_revisions WHERE insight_id IN (SELECT id FROM insights WHERE workspace_id=?)', (wid,))
            c.execute('DELETE FROM evidence WHERE workspace_id=?', (wid,))
            c.execute("UPDATE insights SET content='{}',pattern_key='deleted:'||id,status='invalidated',invalidated=1 WHERE workspace_id=?", (wid,))
            c.execute("UPDATE profile_snapshots SET content='{}',invalidated=1 WHERE workspace_id=?", (wid,))
            c.execute('DELETE FROM analysis_batches WHERE workspace_id=?', (wid,))
            c.execute("UPDATE analysis_runs SET result=NULL,error=NULL,status=CASE WHEN status IN ('queued','running') THEN 'cancelled' ELSE 'interrupted' END,scope='{}' WHERE workspace_id=?", (wid,))
            c.execute('DELETE FROM conversations WHERE workspace_id=? AND id=?', (wid, cid))
            c.execute('UPDATE workspaces SET data_version=data_version+1 WHERE id=?', (wid,))
        return {'deleted': True, 'derived_content_cleared': True}
