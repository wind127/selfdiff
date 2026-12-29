from hashlib import sha256
import json
from selfdiff.errors import AppError
from selfdiff.models import InsightDraft
from selfdiff.evidence import validate_evidence
from selfdiff.insights import save_insight, list_insights
from selfdiff.store.repository import encoded, uid
from .jobs import get_run
from .prompts import prompt, SCHEMA

MAX_CHARS = 24000
MAX_MESSAGES = 40
MAX_REVIEWS = 64


def material_for(repo, scope):
    return [dict(id=m['id'], version=m['version'], conversation_id=m['conversation_id'], source=m['source'],
                 text=m['text'], occurred_at=m['occurred_at'], content_kind=m['content_kind'])
            for m in repo.messages(scope['workspace_id'], limit=100000, scope=scope)
            if m['role'] == 'user' and m['content_kind'] not in ('quoted', 'hypothetical', 'tool')]


def chunks(messages):
    current, count = [], 0
    for m in messages:
        for start in range(0, len(m['text']), 8000):
            part = dict(m, text=m['text'][start:start+8000])
            size = len(encoded(part))
            if current and (count+size > MAX_CHARS or len(current) >= MAX_MESSAGES):
                yield current
                current, count = [], 0
            current.append(part)
            count += size
    if current:
        yield current


def prepare_analysis(repo, scope):
    material = material_for(repo, scope)
    return {'message_count': len(material), 'batch_count': len(list(chunks(material))),
            'sources': sorted({m['source'] for m in material}), 'scope': scope,
            'notice': '启动后，模型服务会收到所选发言、分析范围、来源、时间，以及资料空间、会话和消息的 ID。'
                      '复核时还会发送候选发现和原文引用。未限定来源或日期时，可能一并发送既有主题键和审阅状态。'
                      '费用由服务商决定。'}


def _alive(repo, run):
    with repo.db.transaction() as c:
        row = c.execute('SELECT r.status,w.data_version FROM analysis_runs r JOIN workspaces w ON w.id=r.workspace_id WHERE r.id=?', (run['id'],)).fetchone()
        if row['status'] != 'running':
            return False
        if row['data_version'] != run['data_version']:
            c.execute("UPDATE analysis_runs SET status='interrupted',error='source_updated' WHERE id=?", (run['id'],))
            return False
        return True


def review_context(material, candidate):
    """Reserve both comparison periods before adding supporting and other contexts."""
    budget = MAX_CHARS - len(encoded(candidate)) - 512
    if budget < 500:
        return None
    refs = {(r['message_id'], r['version']): r['quote'] for r in candidate['evidence']}
    ordered = []
    for period in ('A', 'B'):
        representative = next((m for m in material if m.get('period') == period), None)
        if representative:
            ordered.append(representative)
    ordered += [m for m in material if (m['id'], m['version']) in refs]
    # Round-robin dates/sources via the original ordered material, without prefix-only truncation.
    ordered += material
    result, seen, size = [], set(), 0
    for m in ordered:
        key = (m['id'], m['version'], m.get('period'))
        if key in seen:
            continue
        seen.add(key)
        excerpt = dict(m, text=refs.get((m['id'], m['version']), m['text'])[:min(1500, max(100, budget//4))])
        length = len(encoded(excerpt))
        if size + length <= budget:
            result.append(excerpt)
            size += length
    periods = {m.get('period') for m in material if m.get('period')}
    if not periods.issubset({m.get('period') for m in result}):
        return None
    return result


def execute_run(repo, rid, provider):
    run = get_run(repo, rid)
    english = run['scope'].get('language') == 'en'
    if run['status'] != 'queued':
        return
    with repo.db.transaction() as c:
        c.execute("UPDATE analysis_runs SET status='running' WHERE id=? AND status='queued'", (rid,))
    try:
        scope = run['scope']
        if run['mode'] == 'comparison':
            a, b = scope['period_a'], scope['period_b']
            left = material_for(repo, dict(scope, start=a['start'], end=a['end']))
            right = material_for(repo, dict(scope, start=b['start'], end=b['end']))
            material = [dict(m, period='A') for m in left]+[dict(m, period='B') for m in right]
            if not left or not right:
                _finish(repo, rid, 'insufficient', {'summary': 'Both periods need dated user messages.' if english else '两个时期均需有带时间的用户材料。'})
                return
        else:
            material = material_for(repo, scope)
        batches = list(chunks(material))
        with repo.db.transaction() as c:
            c.execute('UPDATE analysis_runs SET total_batches=? WHERE id=?', (len(batches), rid))
            restricted = run['mode'] == 'comparison' or any(scope.get(key) for key in ('source_ids', 'start', 'end'))
            known = [] if restricted else [dict(r) for r in c.execute('SELECT pattern_key,status FROM insights WHERE workspace_id=? AND invalidated=0 LIMIT 100', (run['workspace_id'],))]
        if not batches:
            _finish(repo, rid, 'insufficient', {'summary': 'No eligible user messages in this selection.' if english else '所选范围内没有可分析的用户发言。'})
            return
        candidates, rejected, successes, failures, unreviewed = [], 0, 0, 0, 0
        allowed = {(m['id'], m['version']) for m in material}
        for batch in batches:
            if not _alive(repo, run):
                return
            digest = sha256(encoded([run['mode'], scope, batch, provider.__class__.__name__, getattr(provider, 'model', ''), getattr(provider, 'base_url', '')]).encode()).hexdigest()
            with repo.db.transaction() as c:
                cached = c.execute('SELECT payload FROM analysis_batches WHERE workspace_id=? AND input_hash=? LIMIT 1', (run['workspace_id'], digest)).fetchone()
            try:
                response = json.loads(cached['payload']) if cached else provider.complete_json(prompt('extract', run['mode'], scope, batch, known=known), SCHEMA)
                if not isinstance(response.get('insights'), list):
                    raise AppError('provider_format', '模型未返回可读取的发现列表。')
                if not _alive(repo, run):
                    return
                for raw in response['insights'][:30]:
                    try:
                        draft = InsightDraft.model_validate(raw)
                        checked = validate_evidence(repo, run['workspace_id'], draft.evidence)
                        if not checked['valid'] or any((e.message_id, e.version) not in allowed for e in draft.evidence):
                            rejected += 1
                        else:
                            candidates.append(draft.model_dump())
                    except ValueError:
                        rejected += 1
                unreviewed += max(0, len(response['insights']) - 30)
                successes += 1
                with repo.db.transaction() as c:
                    # Repeat version/state check inside the transaction to close deletion races.
                    current = c.execute('SELECT data_version FROM workspaces WHERE id=?', (run['workspace_id'],)).fetchone()[0]
                    state = c.execute('SELECT status FROM analysis_runs WHERE id=?', (rid,)).fetchone()[0]
                    if current != run['data_version'] or state != 'running':
                        return
                    if not cached:
                        c.execute('INSERT INTO analysis_batches(id,workspace_id,run_id,input_hash,payload) VALUES(?,?,?,?,?)', (uid(), run['workspace_id'], rid, digest, encoded(response)))
                    c.execute('UPDATE analysis_runs SET completed_batches=?,rejected_candidates=? WHERE id=?', (successes, rejected, rid))
            except AppError:
                failures += 1
        accepted_ids, reviewed_count = set(), 0
        if candidates and _alive(repo, run):
            # Aggregate repeated patterns across extraction batches, then review every group up to
            # an explicit limit. Overflow is reported as partial, never silently successful.
            merged = {}
            for candidate in candidates:
                key = candidate['pattern_key'].casefold().strip()
                if key not in merged:
                    merged[key] = candidate
                else:
                    refs = {encoded(r): r for r in merged[key]['evidence'] + candidate['evidence']}
                    merged[key]['evidence'] = list(refs.values())[:30]
            groups = list(merged.values())
            unreviewed += max(0, len(groups) - MAX_REVIEWS)
            for candidate in groups[:MAX_REVIEWS]:
                if not _alive(repo, run):
                    return
                context = review_context(material, candidate)
                if context is None:
                    unreviewed += 1
                    continue
                try:
                    reviewed = provider.complete_json(prompt('review', run['mode'], scope, context, [candidate], known), SCHEMA)
                    if not isinstance(reviewed.get('insights'), list):
                        raise AppError('provider_format', '复核结果格式无效。')
                    reviewed_count += 1
                    unreviewed += max(0, len(reviewed['insights']) - 30)
                    for raw in reviewed['insights'][:30]:
                        if not _alive(repo, run):
                            return
                        refs = raw.get('evidence', []) if isinstance(raw, dict) else []
                        if any(not isinstance(r, dict) or (r.get('message_id'), r.get('version')) not in allowed for r in refs):
                            rejected += 1
                            continue
                        outcome = save_insight(repo, rid, raw)
                        if outcome['accepted']:
                            accepted_ids.add(outcome['id'])
                        else:
                            rejected += 1
                except AppError:
                    failures += 1
        if not _alive(repo, run):
            return
        with repo.db.transaction() as c:
            c.execute('UPDATE analysis_runs SET rejected_candidates=? WHERE id=?', (rejected, rid))
        findings = [i for i in list_insights(repo, run['workspace_id']) if i['id'] in accepted_ids and i['run_id'] == rid]
        accepted = len(findings)
        status = 'partial' if (failures or unreviewed) and successes else ('failed' if failures else ('succeeded' if accepted else 'insufficient'))
        if english:
            summary = (f"Saved {accepted} cited finding{'s' if accepted != 1 else ''} for your review." if accepted
                       else 'No new findings passed the evidence and scope checks. This does not rule out similar experiences.')
            if unreviewed:
                summary += f' Candidates awaiting review: {unreviewed}. Try a narrower selection.'
            note = 'Review these findings against the source messages. They cover only the imported material.'
        else:
            summary = f'本次保存了 {accepted} 项可回查、待本人确认的发现。' if accepted else '本次没有通过证据与范围校验的新发现；不能据此判断你没有相关经历。'
            if unreviewed:
                summary += f' 还有 {unreviewed} 项候选未复核，请缩小范围后重试。'
            note = '待本人确认；材料记录范围不等于现实全部经历。'
        _finish(repo, rid, status, {'accepted': accepted, 'insights': findings, 'summary': summary, 'classification': 'uncertain',
                                  'reviewed_candidates': reviewed_count, 'unreviewed_candidates': unreviewed,
                                  'scope': scope, 'note': note}, run['data_version'])
    except Exception:
        # Deliberately omit exception text: HTTP errors and malformed data may contain secrets.
        _finish(repo, rid, 'failed', {'summary': 'Analysis failed. Check the model settings and try again.' if english else '分析未完成；请检查模型配置并重试。'}, run['data_version'])


def _finish(repo, rid, status, result, expected_version=None):
    with repo.db.transaction() as c:
        row = c.execute('SELECT r.status,w.data_version FROM analysis_runs r JOIN workspaces w ON w.id=r.workspace_id WHERE r.id=?', (rid,)).fetchone()
        if row and row['status'] == 'running' and (expected_version is None or row['data_version'] == expected_version):
            c.execute('UPDATE analysis_runs SET status=?,result=? WHERE id=?', (status, encoded(result), rid))
