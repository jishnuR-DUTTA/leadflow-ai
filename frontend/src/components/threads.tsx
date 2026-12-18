"use client"

import { useState } from "react"
import {useSearchParams} from "next/navigation"
import Link from "next/link"
import {toast} from "sonner"
import {useRead,useRows,useWrite} from "./workspace"
import {Data,Panel,Confirm,Process,Fields,Grid,Blank} from "./shared"
import {LeadTags,BookingHistory} from "./lead"
import {receiptText} from "./simulator"
import {bookingOptions,masked,matches,utc} from "@/lib/records"
import type {Lead,NormalizedLeadEvent,ReplyPayload} from "@/lib/generated"

function Reply({lead,event}:{lead:Lead;event:NormalizedLeadEvent}){
  const reply=useWrite("reply")
  const [text,set]=useState("")
  const [prior,remember]=useState<ReplyPayload>()
  const [notice,report]=useState("")
  const [choice,pick]=useState("Custom")
  const auto=lead.automation
  const options=[["Custom",""],["Clarification","Budget INR 80000. Launch in 20 days."],["Request a person","Please connect me to a human."],["Opt out","Please stop contacting me."],
    ...(!lead.opted_out && !auto?.takeover ? bookingOptions(auto,event.source,event.conversation_id):[])]
  async function send(){
    const body=prior??{source:event.source,conversation_id:event.conversation_id,event_id:"lf-"+crypto.randomUUID(),timestamp:new Date().toISOString(),message:text.trim()}
    remember(body)
    try{
      const r=await reply.mutateAsync({params:{id:lead.id},body})
      const result=receiptText(r)
      report(result);toast.message(result);remember(undefined);set("");pick("Custom")
    }catch{report("Check history before retrying. Retry preserves the original event ID.")}
  }
  return <div className="stack">
    <label className="field">Reply example<select disabled={!!prior} value={choice} onChange={e=>{
      pick(e.target.value);set(options.find(o=>o[0]===e.target.value)?.[1]??"")
    }}>{options.map(([label])=><option key={label}>{label}</option>)}</select></label>
    <label className="field">Synthetic customer reply<textarea disabled={!!prior} rows={3} maxLength={4000} value={text} onChange={e=>set(e.target.value)}/></label>
    <p className="muted">Inbound simulation only. May consume Gemini quota. A reply never overrides an opt-out or human hold.</p>
    {notice&&<p role="status">{notice}</p>}
    <div className="toolbar">
      <Confirm label={prior?"Retry same reply":"Submit reply"} disabled={!text.trim()} detail={"Record this inbound message for "+event.conversation_id+"? Booking commands can change a simulated reservation. "+text} pending={reply.isPending} run={send}/>
      {prior&&!reply.isPending&&<button className="jump" onClick={()=>{remember(undefined);set("");report("");pick("Custom")}}>Discard draft</button>}
      <Process id={lead.id}/>
    </div>
  </div>
}

function Thread({lead,events,initial}:{lead:Lead;events:NormalizedLeadEvent[];initial:string|null}){
  const actions=useRead("leadActions",{id:lead.id})
  const threads=Array.from(new Map(events.map(e=>[e.source+":"+e.conversation_id,e])).entries()).reverse()
  const [selected,select]=useState(initial)
  const [key,event]=threads.find(([k])=>k===selected)??threads[0]
  const auto=lead.automation
  const same=(r:{source:string|null;conversation_id:string|null})=>r.source===event.source&&r.conversation_id===event.conversation_id
  return <>
    <label className="field">Conversation<select value={key} onChange={e=>select(e.target.value)}>{threads.map(([k,e])=><option key={k} value={k}>{e.source} · {e.conversation_id}</option>)}</select></label>
    <LeadTags lead={lead}/>
    <Fields values={{"Lead score":lead.score,"Clarification":lead.qualification?.state,"Questions":lead.qualification?.questions,"Booking stage":auto?.stage}}/>
    <Data query={actions}>{rows=>{
      const messages=[...events.filter(same).map(e=>({at:e.timestamp,out:false,body:e.message,label:"Customer · received"})),
        ...rows.filter(a=>same(a)&&a.message).map(a=>({at:a.completed_at??a.created_at,out:true,body:a.message,label:"Simulation · "+a.status}))]
      return <div className="stack max-h-96 overflow-y-auto rounded-lg bg-background p-3">
        {messages.sort((a,b)=>Date.parse(a.at)-Date.parse(b.at)).map((m,i)=><div key={i} className={"max-w-[88%] rounded-lg border p-3 "+(m.out?"self-end border-primary/50 bg-primary/15":"self-start bg-sidebar")}>
          <div className="mb-1 text-xs text-muted-foreground">{m.label} · {utc(m.at)} UTC</div><p className="whitespace-pre-wrap wrap-anywhere">{m.body}</p>
        </div>)}
      </div>
    }}</Data>
    <Reply key={key} event={event} lead={lead}/>
  </>
}

function ThreadDetail({lead}:{lead:Lead}){
  const history=useRead("activities",{id:lead.id})
  const thread=useSearchParams().get("thread")
  return <Panel title={lead.name??lead.id}><Data query={history}>{rows=>{
    const events=rows.flatMap(r=>r.event?[r.event]:[])
    return events.length?<Thread lead={lead} events={events} initial={thread}/>:<Blank>No captured conversations for this lead.</Blank>
  }}</Data></Panel>
}

export function Conversations(){
  const leads=useRows("leads")
  const [id,select]=useState(useSearchParams().get("id"))
  const [search,find]=useState("")
  return <Data query={leads} stamp>{rows=>{
    const visible=rows.filter(l=>matches(l,search))
    const lead=visible.find(l=>l.id===id)??visible[0]
    return <div className="grid items-start gap-4 lg:grid-cols-[260px_minmax(0,1fr)]">
      <Panel title="Customers"><label className="field">Search conversations<input value={search} onChange={e=>find(e.target.value)}/></label>
        <div className="max-h-44 overflow-y-auto lg:max-h-[65vh]">
          {visible.map(l=><button key={l.id} onClick={()=>select(l.id)} aria-pressed={lead===l}
            className="block w-full rounded-md p-2 text-left hover:bg-muted aria-pressed:bg-accent">
            <strong className="block truncate">{l.name??l.id.slice(0,8)}</strong>
            <span className="text-xs text-muted-foreground">{masked(l)} · {l.source}</span>
          </button>)}
        </div>
      </Panel>
      {lead?<ThreadDetail lead={lead} key={lead.id}/>:<Blank>No matching customer.</Blank>}
    </div>
  }}</Data>
}

export function Bookings(){
  const leads=useRows("leads"),meetings=useRows("bookings")
  const [states,set]=useState<string[]>([]),[id,pick]=useState("")
  return <Data query={leads} stamp>{rows=><Data query={meetings}>{records=>{
    const names=new Map(rows.map(l=>[l.id,l.name]))
    const all=[...records.map(r=>({...r,deadline:null})),...rows.flatMap(l=>{
      const a=l.automation
      if(!a?.stage || ["not_started","booked","cancelled"].includes(a.stage))return []
      return [{id:null,state:a.stage,lead_id:l.id,conversation_id:a.conversation_id,starts_at:null,deadline:a.deadline,provider:"Simulation",created_at:null}]
    })]
    const visible=all.filter(r=>!states.length||states.includes(r.state))
    return <>
      <Panel title="Simulated consultations">
        <p className="muted">All times UTC. No external invites or meeting links. Select a record to inspect its history.</p>
        <div className="toolbar">{[...new Set(all.map(r=>r.state))].map(s=><label key={s}><input type="checkbox" checked={states.includes(s)} onChange={()=>set(states.includes(s)?states.filter(t=>t!==s):[...states,s])}/> {s}</label>)}</div>
        <Grid key={states.join()} headers={["Customer","State","Slot UTC","Expiry UTC","Provider","Booking ID","Conversation","Created UTC","Lead ID"]}
          rows={visible.map(r=>[<button key={r.lead_id} className="jump" onClick={()=>pick(r.lead_id)}>{names.get(r.lead_id)??r.lead_id.slice(0,8)}</button>,r.state,utc(r.starts_at),utc(r.deadline),r.provider,r.id,r.conversation_id,utc(r.created_at),r.lead_id])}/>
      </Panel>
      {visible.some(r=>r.lead_id===id)&&<BookingDetail id={id}/>}
    </>
  }}</Data>}</Data>
}

function BookingDetail({id}:{id:string}){
  const q=useRead("booking",{id})
  return <Panel title="Booking history"><BookingHistory id={id}/>
    <Data query={q}>{({conversation:c})=>c.channel&&c.conversation_id?
      <Link className="jump" href={"/conversations?id="+id+"&thread="+encodeURIComponent(c.channel+":"+c.conversation_id)}>Select a slot, cancel or reschedule via the current conversation →</Link>:null}</Data>
  </Panel>
}
