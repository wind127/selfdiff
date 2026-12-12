from datetime import datetime, timezone
from html import escape
import json
import re
import unicodedata
from selfdiff.insights import list_insights
from selfdiff.comparison import list_snapshots
from selfdiff.errors import AppError


UNSAFE_REVIEW = re.compile(
    r'[\x00-\x1f\x7f-\x9f<>\u200b-\u200f\u202a-\u202e\u2066-\u2069\ufeff]|\]\s*\('
    r'|https?://\S+|[\w.+-]+@[\w.-]+\.\w+|[A-Za-z0-9+/=_-]{32,}'
    r'|(?:sk-|ghp_|Bearer\s+)\S+|(?:api[_-]?key|密码|密钥|token|password)\s*[:：=]\s*\S+',
    re.I,
)


def _comparable(text):
    return ''.join(unicodedata.normalize('NFKC', text).casefold().split())


def export_memory_review(repo, wid, iid, revision):
    with repo.db.transaction() as conn:
        row = conn.execute("""
            SELECT r.text, i.content FROM insights i
            JOIN workspaces w ON w.id=i.workspace_id
            JOIN insight_revisions r ON r.insight_id=i.id AND r.version=i.revision
            WHERE i.workspace_id=? AND w.demo=0 AND i.id=? AND i.revision=? AND i.invalidated=0
              AND i.status='confirmed' AND r.verdict='confirmed' AND r.origin='user_revision'
        """, (wid, iid, revision)).fetchone()
        if not row:
            raise AppError('review', '仅能导出当前有效且已确认的本人修订，请刷新后核对。', 409)
        text = row['text'].strip()
        if (not text or len(text) > 400 or len(text.splitlines()) != 1
                or _comparable(text) == _comparable(json.loads(row['content'])['observation'])):
            raise AppError('review', '请用自己的话改写为 400 字以内的单行摘要并保存，不能直接使用模型原文。')
        if UNSAFE_REVIEW.search(text):
            raise AppError('review', '请先移除链接、联系方式、凭据或特殊控制字符，再重新保存。')
        records = conn.execute("""
            SELECT c.source, c.external_id AS conversation_id, m.external_id AS message_id,
                   e.version, v.occurred_at AS timestamp, e.relation, v.content_kind, v.role,
                   m.active, m.active_version, m.workspace_id
            FROM evidence e JOIN messages m ON m.id=e.message_id
            JOIN message_versions v ON v.message_id=e.message_id AND v.version=e.version
            JOIN conversations c ON c.id=m.conversation_id
            WHERE e.insight_id=? ORDER BY v.occurred_at, m.external_id, e.relation
        """, (iid,)).fetchall()
    sources = []
    for record in records:
        if (record['workspace_id'] != wid or record['source'] != 'recallnest' or record['role'] != 'user'
                or not record['active'] or record['version'] != record['active_version'] or not record['timestamp']
                or (record['relation'] == 'support' and record['content_kind'] != 'self_report')):
            raise AppError('evidence', '需要有效的 RecallNest 摘录，且支持证据须为本人自述。')
        reference = {key: record[key] for key in ('source', 'conversation_id', 'message_id', 'version', 'timestamp', 'relation')}
        if reference not in sources:
            sources.append(reference)
    if not any(item['relation'] == 'support' for item in sources):
        raise AppError('evidence', '缺少支持证据。')
    return dict(format='selfdiff.memory-review.v1', insight_id=iid, revision=revision,
                verdict='confirmed', origin='user_revision', text=text, sources=sources)


def export_profile(repo, wid, format):
    workspace = repo.workspace(wid)
    insights = list_insights(repo, wid, include_rejected=True)
    data = {'app': 'SelfDiff', 'version': 1, 'exported_at': datetime.now(timezone.utc).isoformat(),
            'workspace': workspace, 'insights': insights, 'snapshots': list_snapshots(repo, wid),
            'conversations': repo.conversations(wid), 'messages': repo.messages(wid, limit=100000)}
    if format == 'json':
        return json.dumps(data, ensure_ascii=False, indent=2).encode()
    if format != 'markdown':
        raise AppError('format', '支持 JSON 或 Markdown 导出。')
    lines = ['# SelfDiff · 个人洞察档案', '', '合成示例' if workspace['demo'] else '本人资料 · 含私密证据，请谨慎保存与分享', '',
             '导出时间：'+data['exported_at'], '所有发现仅反映所导入资料，需本人确认。', '']
    for item in insights:
        lines += ['## '+item['title'], '', '状态：'+item['status'], item['user_text'] or item['observation'], '', '情境：'+item['context'], '', '其他解释：'+'；'.join(item['alternatives']), '', '待确认：'+item['question'], '']
        for ref in item['evidence']:
            lines += ['> '+ref['quote'].replace('\n', '\n> '), '', f"{ref['relation']} · {ref['source']} · {ref['occurred_at'] or '时间未知'}", '']
        for revision in item['history']:
            lines += [f"### 本人修订 v{revision['version']} · {revision['verdict']}", '', revision['text'], '', '理由：'+revision['reason'], '', '记录时间：'+revision['created_at'], '']
    # The complete Markdown archive preserves the same snapshot/history payload as JSON.
    for snapshot in data['snapshots']:
        lines += ['## 历史快照 · '+snapshot['created_at'], '', '    '+json.dumps(snapshot, ensure_ascii=False).replace('\n', '\n    '), '']
    return '\n'.join(lines).encode()


def export_share_card(repo, wid, insight_ids, edited_text):
    workspace = repo.workspace(wid)
    allowed = {i['id'] for i in list_insights(repo, wid)}
    if not insight_ids or any(i not in allowed for i in insight_ids) or not edited_text.strip() or len(edited_text) > 4000:
        raise AppError('share', '请明确选择洞察并确认要公开的摘要文字。')
    badge = '合成示例 · ' if workspace['demo'] else ''
    return '<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>SelfDiff</title><style>body{margin:0;background:#f3f0e8;color:#233b36;font-family:system-ui,sans-serif;padding:8vw}article{max-width:720px;margin:auto;border-top:3px solid;padding-top:24px}p{white-space:pre-wrap;font-size:24px;line-height:1.8}small{color:#6c7268}</style><article><small>'+badge+'SELFDIFF / 见己</small><h1>对自己的理解，也有了新的版本。</h1><p>'+escape(edited_text)+'</p><small>本人选择的公开摘要 · 不是心理诊断</small></article></html>'
