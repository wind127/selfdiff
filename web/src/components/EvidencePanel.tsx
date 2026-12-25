import {useState} from 'react';
import {api,query,errorText,request,saveBlob} from '../api';
import {dimensions,verdicts,date,type Insight,type Workspace,type Message} from '../types';
import Dialog from './Dialog';
export default function EvidencePanel({insight,workspace,onClose,onRefresh,readOnly=false}:{insight:Insight;workspace:Workspace;onClose:()=>void;onRefresh:()=>Promise<void>;readOnly?:boolean}){
 const [text,setText]=useState(insight.user_text||insight.observation),[reason,setReason]=useState(''),[verdict,setVerdict]=useState(['pending','review_required'].includes(insight.status)?'confirmed':insight.status),[error,setError]=useState(''),[note,setNote]=useState(''),[busy,setBusy]=useState(false),[context,setContext]=useState<Message[]>([]);
 async function save(value=verdict){setBusy(true);setError('');try{await api('/insights/'+insight.id+'/revisions',{method:'POST',json:{workspace_id:workspace.id,verdict:value,text,reason,expected_revision:insight.revision}});await onRefresh();setNote('已保存你的修订');}catch(e){setError(errorText(e));}finally{setBusy(false);}}
 async function downloadReview(){
   setBusy(true);setError('');setNote('');
   try {
     const response=await request('/exports/memory-review',{method:'POST',json:{
       workspace_id:workspace.id,insight_id:insight.id,expected_revision:insight.revision
     }});
     saveBlob(await response.blob(),'selfdiff-review-'+insight.id.slice(0,8)+'-v'+insight.revision+'.json');
   } catch(e){setError(errorText(e));} finally {setBusy(false);}
 }
 return <Dialog title="洞察与证据" onClose={onClose}><div className="detail-title"><div className="detail-meta"><span className="meta-chip">{dimensions[insight.dimension]}</span><span className={'verdict '+insight.status}>{verdicts[insight.status]}</span>{workspace.demo&&<span className="meta-chip demo">合成示例</span>}</div><h2>{insight.title}</h2><p className="detail-observation">{insight.observation}</p></div><section className="detail-section"><div className="detail-grid"><div><h3>适用的情境</h3><p>{insight.context}</p></div><div><h3>还有哪些解释</h3>{insight.alternatives.map((a,i)=><p key={i}>{a}</p>)}</div></div><p className="annotation-question">{insight.question}</p></section>
 <section className="detail-section"><h3>回到原话</h3><p className="hint">来自 {insight.independent_conversations} 段独立会话；数量不代表科学置信度。</p><div className="evidence-list">{insight.evidence.map((e,i)=><article className={'evidence '+e.relation} key={i}><div className="evidence-meta"><span className={'evidence-tag '+e.relation}>{e.relation==='support'?'支持':e.relation==='counter'?'反例':'情境'}</span><span className="evidence-provenance">{e.source} / {date(e.occurred_at)} / 原文版本 {e.version}</span></div><blockquote>{e.quote}</blockquote><button className="text-button evidence-link" onClick={()=>void api<Message[]>('/messages'+query({workspace_id:workspace.id,conversation_id:e.conversation_id})).then(setContext).catch(e=>setError(errorText(e)))}>查看这段会话</button></article>)}</div>{!insight.evidence.some(e=>e.relation==='counter')&&<p className="hint counter-absent">当前资料未检索到反例，不代表现实中不存在。</p>}
 {context.length>0&&<details className="context-drawer" open><summary>当前会话上下文</summary><div className="context-messages">{context.map(m=><p className={'context-message '+m.role} key={m.id}><strong>{m.role==='user'?'本人':'AI 助手'}：</strong>{m.text}</p>)}</div></details>}</section>
 {!readOnly&&<section className="detail-section revision-form"><h3>这像你吗？</h3><p className="small quiet">保留你自己的说法。修订会留下版本记录，不改动历史原话。</p><div className="verdict-controls">{['confirmed','partial','rejected'].map(v=><button key={v} aria-pressed={verdict===v} className={'verdict-option '+v+(verdict===v?' selected':'')} onClick={()=>setVerdict(v)}>{verdicts[v]}</button>)}</div><label>你的表述<textarea value={text} onChange={e=>setText(e.target.value)} maxLength={4000}/></label><label>修订理由<input value={reason} onChange={e=>setReason(e.target.value)} maxLength={2000} placeholder="可以补充适用条件、反例或遗漏的信息"/></label>{error&&<p role="alert" className="error">{error}</p>}{note&&<p role="status" className="notice">{note}</p>}<div className="revision-actions"><button className="primary" disabled={busy} onClick={()=>void save()}>保存我的修订</button>{insight.status==='rejected'&&<button onClick={()=>void save('reopen')}>重新审阅这项发现</button>}</div></section>}
 {insight.history.length>0&&<section className="detail-section"><h3>你的修订记录</h3><div className="revision-timeline">{insight.history.map(h=><article className="revision-entry" key={h.version}><div className="revision-meta"><span className="revision-ver">版本 {h.version}</span><span className={'verdict '+h.verdict}>{verdicts[h.verdict]}</span><span className="small quiet revision-date">{h.created_at}</span></div><p>{h.text}</p>{h.reason&&<p className="small revision-reason">理由：{h.reason}</p>}</article>)}</div></section>}
 {!readOnly&&!workspace.demo&&insight.status==='confirmed'&&insight.evidence.every(item=>item.source==='recallnest')&&(
   <section className="detail-section">
     <h3>离线复核</h3>
     <p className="hint">用自己的话改写并保存为 400 字以内的单行摘要。请去掉敏感信息。下载的明文 JSON 仅含这一条已保存的表述、修订标识和证据索引，不会写入记忆。</p>
     <button disabled={busy||text!==insight.user_text||verdict!=='confirmed'} onClick={()=>void downloadReview()}>下载待复核 JSON</button>
   </section>
 )}
 </Dialog>;
}
