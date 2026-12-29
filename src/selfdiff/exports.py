from datetime import datetime, timezone
from html import escape
import json
import re
import unicodedata
from selfdiff.insights import list_insights
from selfdiff.comparison import list_snapshots
from selfdiff.errors import AppError
from selfdiff.models import OutputLanguage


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


def export_profile(repo, wid, format, language: OutputLanguage = 'zh-CN'):
    workspace = repo.workspace(wid)
    insights = list_insights(repo, wid, include_rejected=True)
    data = {'app': 'SelfDiff', 'version': 1, 'exported_at': datetime.now(timezone.utc).isoformat(),
            'workspace': workspace, 'insights': insights, 'snapshots': list_snapshots(repo, wid),
            'conversations': repo.conversations(wid), 'messages': repo.messages(wid, limit=100000)}
    if format == 'json':
        return json.dumps(data, ensure_ascii=False, indent=2).encode()
    if format != 'markdown':
        raise AppError('format', '支持 JSON 或 Markdown 导出。')
    # Localize the template only. Never translate evidence or rewrite saved content.
    english = language == 'en'
    def label(zh, en):
        return en if english else zh

    warning = label('本人资料 · 含私密证据，请谨慎保存与分享', 'Private evidence included. Store and share with care.')
    lines = ['# SelfDiff · '+label('个人洞察档案', 'Personal profile'), '',
             label('合成示例', 'Synthetic example') if workspace['demo'] else warning, '',
             label('导出时间：', 'Exported at: ')+data['exported_at'],
             label('所有发现仅反映所导入资料，需本人确认。', 'Review each finding. It reflects only the imported material.'), '']
    for item in insights:
        lines += ['## '+item['title'], '', label('状态：', 'Status: ')+item['status'],
                  item['user_text'] or item['observation'], '', label('情境：', 'Context: ')+item['context'], '',
                  label('其他解释：', 'Other explanations: ')+label('；', ' / ').join(item['alternatives']),
                  '', label('待确认：', 'Question: ')+item['question'], '']
        for ref in item['evidence']:
            when = ref['occurred_at'] or label('时间未知', 'Time unknown')
            lines += ['> '+ref['quote'].replace('\n', '\n> '), '', f"{ref['relation']} · {ref['source']} · {when}", '']
        for revision in item['history']:
            lines += ['### '+label('本人修订', 'My revision')+f" v{revision['version']} · {revision['verdict']}", '',
                      revision['text'], '', label('理由：', 'Reason: ')+revision['reason'], '',
                      label('记录时间：', 'Recorded at: ')+revision['created_at'], '']
    # The complete Markdown archive preserves the same snapshot/history payload as JSON.
    for snapshot in data['snapshots']:
        lines += ['## '+label('历史快照', 'Snapshot')+' · '+snapshot['created_at'], '',
                  '    '+json.dumps(snapshot, ensure_ascii=False).replace('\n', '\n    '), '']
    return '\n'.join(lines).encode()


def export_share_card(repo, wid, insight_ids, edited_text, language: OutputLanguage = 'zh-CN'):
    workspace = repo.workspace(wid)
    allowed = {i['id'] for i in list_insights(repo, wid)}
    if not insight_ids or any(i not in allowed for i in insight_ids) or not edited_text.strip() or len(edited_text) > 4000:
        raise AppError('share', '请明确选择洞察并确认要公开的摘要文字。')
    english = language == 'en'
    badge = ('Synthetic example · ' if english else '合成示例 · ') if workspace['demo'] else ''
    brand = 'SELFDIFF' if english else 'SELFDIFF / 见己'
    heading = 'How my understanding of myself has changed' if english else '对自己的理解，也有了新的版本。'
    notice = ('I chose to share this summary. It is not a clinical diagnosis.'
              if english else '本人选择的公开摘要 · 不是心理诊断')
    return (f'<!doctype html><html lang="{"en" if english else "zh-CN"}"><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1"><title>SelfDiff</title>'
            '<style>body{margin:0;background:#f3f0e8;color:#233b36;font-family:system-ui,sans-serif;padding:8vw}'
            'article{max-width:720px;margin:auto;border-top:3px solid;padding-top:24px}'
            'p{white-space:pre-wrap;font-size:24px;line-height:1.8}small{color:#6c7268}</style>'
            f'<article><small>{badge}{brand}</small><h1>{heading}</h1><p>{escape(edited_text)}</p>'
            f'<small>{notice}</small></article></html>')
