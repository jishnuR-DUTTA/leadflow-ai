"use client"

import {useState} from "react"
import {useSearchParams} from "next/navigation"
import {z} from "zod"
import {Button} from "./ui/button"
import {Data, Operation, Panel, Tabs, Fields, Grid, Tags, Blank} from "./shared"
import {useRead,useRows} from "./workspace"
import {Qualification, History, Actions, LeadTags, ThreadLink} from "./lead"
import {Operator, Resolution, type Lead} from "@/lib/generated"
import {canRetry, matches, percent, utc} from "@/lib/records"

function LeadControls({lead:l,open}:{lead:Lead;open:boolean}){
  const [owner,set]=useState("demo.operator")
  const held=l.automation?.takeover || l.status==="Handed Over"
  const block=l.opted_out||open
  return <Panel title="Automation controls">
    <LeadTags lead={l}/>
    <p className="muted wrap-anywhere">{l.name??"Unnamed"} · {l.id}</p>
    <div className="toolbar">
      <label className="field">Operator alias<input value={owner} onChange={e=>set(e.target.value)}/></label>
      <Operation name={held?"release":"takeover"} params={{id:l.id}} body={{owner}}
        label={held?"Release lead":"Take over lead"} disabled={!Operator.safeParse({owner}).success||!!(held&&block)}
        detail={(held?"Allow future automation without resending old work.":"Pause automation and cancel pending work.")+" Lead "+l.id+" · "+owner}/>
    </div>
    <p className="muted">Release requires no open review, unfinished capture or opt-out. The API verifies consent and all holds.</p>
    <ThreadLink id={l.id}/>
    <details><summary>Qualification and supporting evidence</summary><Qualification lead={l}/></details>
    <details><summary>Activity history</summary><History id={l.id}/></details>
  </Panel>
}

function Linked({id}:{id:string}){
  const q=useRead("lead",{id}),reviews=useRows("reviews",{resolved:"false"})
  return <Data query={q}>{l=><Data query={reviews}>{rows=><LeadControls key={id} lead={l} open={rows.some(r=>r.lead_id===id)}/>}</Data>}</Data>
}

function ControlDirectory(){
  const q=useRows("leads")
  const [id,set]=useState(""),[search,find]=useState("")
  return <Data query={q} stamp>{rows=>{
    const list=rows.filter(l=>matches(l,search))
    const lead=list.find(l=>l.id===id)??list[0]
    return <>
      <div className="toolbar"><label className="field">Search customer<input value={search} onChange={e=>find(e.target.value)}/></label>
        <label className="field">Lead<select value={lead?.id??""} onChange={e=>set(e.target.value)}>{list.map(l=><option key={l.id} value={l.id}>{l.name??"Unnamed"} · {l.id.slice(0,8)}</option>)}</select></label>
      </div>
      {lead?<Linked id={lead.id}/>:<Blank>No matching lead.</Blank>}
    </>
  }}</Data>
}

function ReviewItem({id}:{id:string}){
  const q=useRead("review",{id})
  const [owner,set]=useState("demo.operator"),[notes,write]=useState("")
  const valid=Resolution.safeParse({notes:notes.trim()}).success && !/@|https?:|\d{7,}/i.test(notes)
  return <Data query={q}>{r=><div className="pair">
    <Panel title="Review detail">
      <Tags items={[r.priority,r.status,r.classification]}/>
      <Fields values={{Reason:r.reason,Owner:r.owner,Confidence:percent(r.confidence),Source:r.source,Flags:r.context?.flags,
        Missing:r.context?.missing,Category:r.context?.category,Conversation:r.conversation_id,Notes:r.notes,
        "Review ID":id,"Lead ID":r.lead_id,"Event ID":r.event_id}}/>
      {!r.resolved_at&&<>
        <label className="field">Assign to operator alias<input value={owner} onChange={e=>set(e.target.value)}/></label>
        <Operation name="assign" params={{id}} body={{owner}} label="Assign review"
          detail={"Assign "+id+" to "+owner+" and keep automation paused."} disabled={!Operator.safeParse({owner}).success}/>
        <label className="field">Resolution notes · omit contact details and secrets<textarea maxLength={400} value={notes} onChange={e=>write(e.target.value)}/></label>
        <Operation name="resolve" params={{id}} body={{notes:notes.trim()}} label="Resolve review"
          detail={"Close "+id+"? Automation stays paused until a separate permitted release."} disabled={!valid}/>
        <p className="muted">Use at least three characters. Resolving a review does not release automation.</p>
      </>}
    </Panel>
    {r.lead_id?<Linked id={r.lead_id}/>:<Panel>Identity conflict without a linked customer. Reconcile separately before taking action.</Panel>}
  </div>}</Data>
}

function Queue({resolved,initial}:{resolved:boolean;initial:string|null}){
  const q=useRows("reviews",{resolved:resolved?"true":"false"})
  const [id,set]=useState(initial)
  return <Data query={q} stamp>{rows=>rows.length?<><Panel>
    <Grid headers={["Reason","Priority","Grade","Confidence","Owner","Status","Created UTC","Resolved UTC","Lead ID","Review ID"]}
      rows={rows.map(r=>[<button className="jump min-w-32" key={r.id} onClick={()=>set(r.id)}>{r.reason}</button>,r.priority,r.classification,percent(r.confidence),r.owner,r.status,utc(r.created_at),utc(r.resolved_at),r.lead_id,r.id])}/>
    </Panel>
    {rows.some(r=>r.id===id)&&id?<ReviewItem id={id} key={id}/>:<p className="muted">Select a reason to inspect a review.</p>}</>:<Blank>No reviews in this queue.</Blank>}</Data>
}

export function Reviews(){
  const params=useSearchParams()
  const [tab,set]=useState(params.has("resolved")?"Resolved":"Open")
  return <>
    <Tabs items={["Open","Resolved","Lead controls"]} value={tab} change={set}/>
    {tab==="Lead controls"?<ControlDirectory/>:<Queue resolved={tab==="Resolved"} initial={params.get("id")} key={tab}/>}
  </>
}

function Outbox(){
  const [state,set]=useState<"pending"|"warm"|"failed"|"sent"|"cancelled">("pending")
  const q=useRows("actions",{state:state==="warm"?"pending":state})
  return <Panel>
    <label className="field">Action state<select value={state} onChange={e=>set(e.target.value as typeof state)}>
      <option value="pending">Pending</option><option value="warm">Scheduled follow-ups</option><option value="failed">Failed</option>
      <option value="sent">Completed</option><option value="cancelled">Cancelled or suppressed</option>
    </select></label>
    <Data query={q} stamp>{rows=><Actions key={state} rows={state==="warm"?rows.filter(a=>a.kind==="warm"):rows}/>}</Data>
  </Panel>
}

function Errors(){
  const q=useRows("errors")
  return <Data query={q} stamp>{rows=>{
    if(!rows.length)return <Blank>No unresolved recovery records.</Blank>
    const head=rows[0],params={id:head.error_id}
    return <>
      <Panel title="Recovery queue">
        <Grid headers={["Category","Stage","Status","Attempts","First UTC","Latest UTC","Retry UTC","Source","Error ID"]}
          rows={rows.map(r=>[r.category,r.stage,r.status,r.attempts+" / "+r.max_attempts,utc(r.first_failure),utc(r.latest_failure),utc(r.next_retry),r.source,r.error_id])}/>
      </Panel>
      <Panel title="Oldest unresolved operation">
        <Fields values={{Description:head.description,ID:head.error_id,Lead:head.lead_id,Event:head.event_id,Action:head.action_id,Retryable:head.retryable}}/>
        <p className="muted">Refresh after the retry time. The API checks order, timing, attempt limits and consent. Verification cannot discard an unmatched operation.</p>
        <div className="toolbar">
          <Operation name="retry" label="Retry oldest operation" params={params} body={null}
            disabled={!canRetry(head,q.dataUpdatedAt)} detail={"Replay the oldest encrypted command "+head.error_id+"? May consume Gemini quota."}/>
          <Operation name="reconcile" label="Verify durable completion" params={params} body={null}
            detail={"Resolve "+head.error_id+" only if the matching event is durably complete."}/>
        </div>
      </Panel>
    </>
  }}</Data>
}

function AuditPage({lead}:{lead:string}){
  const [page,set]=useState(0),[trace,filter]=useState("")
  const q=useRead("audit",{lead_id:lead||undefined,limit:50,offset:50*page})
  return <>
    <div className="toolbar">
      <label className="field">Trace ID on this page<input value={trace} onChange={e=>filter(e.target.value)}/></label>
      <Button variant="outline" disabled={!page||q.isFetching} onClick={()=>set(page-1)}>Previous</Button>
      <span>Page {page+1}</span>
      <Button variant="outline" disabled={q.data?.length!==50||q.isFetching} onClick={()=>set(page+1)}>Next</Button>
    </div>
    <Data query={q} stamp>{rows=><Grid size={50} headers={["UTC","Decision","Action","Source","Trace ID","Latency ms","Retries","Tokens","Failure","Model","Prompt","Lead ID","Event"]}
      rows={rows.filter(r=>!trace.trim()||r.trace_id===trace.trim()).map(r=>[utc(r.created_at),r.decision,r.action,r.source,r.trace_id,r.latency_ms,r.retry_count,r.tokens,
        r.failure&&/^[a-z_]{1,50}$/.test(r.failure)?r.failure:r.failure?"Redacted":null,r.model_version,r.prompt_version,r.lead_id,r.event_id])}/>}</Data>
  </>
}

function Audit(){
  const [lead,set]=useState("")
  return <Panel title="Masked workflow events">
    <label className="field">Optional lead UUID<input value={lead} onChange={e=>set(e.target.value.trim())}/></label>
    {!lead||z.guid().safeParse(lead).success?<AuditPage key={lead} lead={lead}/>:<p role="alert">Enter a valid lead ID.</p>}
  </Panel>
}

export function Monitoring(){
  const health=useRead("health",{})
  const [tab,set]=useState("Actions")
  return <>
    <Panel><Fields values={{"FastAPI health":health.isError?"Unavailable":health.data?.status??"Checking…","Worker heartbeat":"Unavailable · no backend telemetry"}}/></Panel>
    <Tabs items={["Actions","Errors","Audit & traces"]} value={tab} change={set}/>
    {tab==="Actions"?<Outbox/>:tab==="Errors"?<Errors/>:<Audit/>}
  </>
}
