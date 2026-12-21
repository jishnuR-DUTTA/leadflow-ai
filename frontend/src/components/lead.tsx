"use client"

import { useState } from "react"
import Link from "next/link"
import { useRead,useRows } from "./workspace"
import { Data, Panel, Grid, Fields, Tags, Process, Tabs } from "./shared"
import { masked, percent, utc } from "@/lib/records"
import type { Lead, Activity } from "@/lib/generated"
import type { Output } from "@/lib/contracts"

export function LeadTags({lead:l}:{lead:Lead}) {
  return <Tags items={[l.classification??"Unclassified",l.status,l.opted_out&&"Opted out",l.automation?.takeover&&"Human takeover",l.qualification?.state]}/>
}

// Visual scale for the services-v1 rubric. The API supplies the grade.
export function ScoreScale({score}:{score?:number|null}){
  return <div className="score-scale">
    {score!=null && <div className="mb-3 flex items-center justify-between font-medium">
      Lead score <span className="text-lg tabular-nums">{score} / 100</span>
    </div>}
    <div className="heat-track" aria-hidden="true">
      {score!=null && <i style={{left:score+"%"}}/>}
    </div>
    <div className="mt-2 flex justify-between text-xs font-medium">
      <span>Cold · 0–39</span><span>Warm · 40–74</span><span>Hot · 75–100</span>
    </div>
  </div>
}

export function Qualification({lead:l}:{lead:Lead}) {
  const q=l.qualification,w=q?.workflow,route=q?.effective_route??w?.route
  const flags=Array.from(new Set([...(q?.flags??[]),...(w?.flags??[])]))
  return <div className="stack">
    <LeadTags lead={l}/>
    {l.score==null ? <p className="muted">Lead score unavailable</p> : <ScoreScale score={l.score}/>}
    <Fields values={{Confidence:percent(l.confidence),Decision:route?.intent,Reason:route?.reason}}/>
    <p>{l.scoring_reason??w?.score?.rationale??"No scoring rationale recorded"}</p>
    {!!flags.length && <div className="notice">Safety flags · {flags.join(", ")}</div>}
    {!q?<p className="muted">Qualification unavailable</p>:<>
      {w?.score && <Grid headers={["Signal","Points","Reason","Evidence"]} rows={Object.entries(w.score.dimensions).map(([name,s])=>[name,s.points,s.reason,s.evidence])}/>}
      <h3>Extracted facts</h3>
      <Fields values={{...q.facts, email: q.facts.email?"See customer details":null,phone:q.facts.phone?"See customer details":null}}/>
      <Fields values={{Missing:q.missing,Questions:q.questions,"Deadline UTC":utc(q.deadline),"Clarification expired":q.clarification_expired,
        Model:q.model,Prompt:q.prompt_version,"Extraction confidence":percent(q.confidence),"Review required":route?.review}}/>
      {w && <details><summary>Confidence and policy evidence</summary><Fields values={{...w.confidence,
        "Original route":w.route.intent,"Fallback":w.on_expiry?.intent,"Proposed":w.proposed,
        "Version":w.version,"Revision":w.revision,"Decided UTC":utc(w.decided_at),"Trace":w.trace_id}}/></details>}
      <details><summary>Supporting excerpts</summary><Evidence id={l.id}/></details>
    </>}
  </div>
}

function Evidence({id}:{id:string}){
  const q=useRead("activities",{id})
  return <Data query={q}>{rows=><Grid headers={["UTC","Source evidence"]} rows={rows.flatMap(r=>r.extraction?.evidence.map(e=>[utc(r.created_at),e])??[])}/>}</Data>
}

export function History({id}:{id:string}) {
  const q=useRead("activities",{id})
  return <Data query={q}>{rows=><div className="stack">
    {!rows.length && "No recorded activity"}
    {rows.toReversed().map((r:Activity)=><details key={r.id}>
      <summary>{utc(r.created_at)} UTC · {r.kind} · {r.status}</summary>
      {r.event && <p className="mb-2 whitespace-pre-wrap wrap-anywhere">{r.event.message}</p>}
      <pre className="max-h-80 overflow-auto whitespace-pre-wrap wrap-anywhere rounded-md bg-background p-3 text-xs">{JSON.stringify(r,null,2)}</pre>
    </details>)}
  </div>}</Data>
}

export function Actions({rows}:{rows:Output<"leadActions">}) {
  return <Grid headers={["Action","Status","Source","Due UTC","Attempts","Last error","Completed UTC","Conversation","Simulated copy","Action ID","Lead ID"]}
    rows={rows.map(a=>[a.kind,a.status,a.source,utc(a.due_at),[a.attempts??"—",a.max_attempts??"—"].join(" / "),
      a.last_error && /^[a-z_]{1,50}$/.test(a.last_error)?a.last_error:a.last_error?"Redacted":null,utc(a.completed_at),
      a.conversation_id,a.message,a.action_id,a.lead_id])}/>
}

export function LeadActions({id}:{id:string}) {
  const q=useRead("leadActions",{id})
  return <Data query={q}>{rows=><><Actions rows={rows}/><div><Process id={id}/></div></>}</Data>
}

export function BookingHistory({id}:{id:string}){
  const q=useRead("booking",{id})
  return <Data query={q}>{({conversation:c,meetings})=><>
    <Fields values={{Stage:c.stage,Channel:c.channel,Conversation:c.conversation_id,"Expiry UTC":utc(c.deadline),
      "Offered UTC":c.slots?.map(utc),"Slot UTC":utc(c.starts_at),Takeover:c.takeover}}/>
    <Grid headers={["Meeting","State","Slot UTC","Created UTC","Provider"]} rows={meetings.map(m=>[m.id,m.state,utc(m.starts_at),utc(m.created_at),m.provider])}/>
    <ThreadLink id={id}/>
  </>}</Data>
}

function LinkedReviews({id}:{id:string}){
  const open=useRows("reviews",{resolved:"false"}),done=useRows("reviews",{resolved:"true"})
  return <Data query={open}>{a=><Data query={done}>{b=><Grid headers={["Reason","Priority","Owner","Status","Created UTC","Notes"]}
    rows={[...a,...b].filter(r=>r.lead_id===id).map(r=>[<Link key={r.id} href={"/human-review?id="+r.id+(r.resolved_at?"&resolved=1":"")} className="jump">{r.reason}</Link>,r.priority,r.owner,r.status,utc(r.created_at),r.notes])}/>}</Data>}</Data>
}

export function ThreadLink({id}:{id:string}) {
  return <Link className="jump" href={"/conversations?id="+id}>Open conversations →</Link>
}

export function LeadPanel({id}:{id:string}){
  const q=useRead("lead",{id})
  const [tab,set]=useState("Qualification")
  return <Panel><Data query={q}>{l=><>
    <div className="flex flex-wrap justify-between gap-3"><div><h2 className="text-lg font-semibold">{l.name??"Unnamed lead"} · {masked(l)}</h2>
      <p className="muted wrap-anywhere">{l.id}</p></div><ThreadLink id={id}/></div>
    <Tabs value={tab} change={set} items={["Qualification","Customer","History","Actions","Bookings","Reviews"]}/>
    {tab==="Qualification"?<Qualification lead={l}/>:tab==="History"?<History id={id}/>:tab==="Actions"?<LeadActions id={id}/>:
    tab==="Bookings"?<BookingHistory id={id}/>:tab==="Reviews"?<LinkedReviews id={id}/>:<>
      <Fields values={{Name:l.name,Company:l.company,Location:l.location,Owner:l.owner,Channels:l.source_history,
        "Opted out":l.opted_out,"Created UTC":utc(l.created_at),"Updated UTC":utc(l.updated_at),"Booking stage":l.automation?.stage}}/>
      <details><summary>Reveal private contact identifiers</summary>
        <Fields values={{Email:l.email,Phone:l.phone,...l.source_ids,"Extracted email":l.qualification?.facts.email,"Extracted phone":l.qualification?.facts.phone}}/>
      </details>
    </>}
  </>}</Data></Panel>
}
