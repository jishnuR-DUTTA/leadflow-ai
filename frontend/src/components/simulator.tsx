"use client"

import {useState} from "react"
import {toast} from "sonner"
import {useQueryClient} from "@tanstack/react-query"
import { WebsitePayload, InstagramPayload, type Result } from "@/lib/generated"
import { presets,draft,type Channel } from "@/lib/scenarios"
import {useRead,useWrite} from "./workspace"
import {Confirm,Data,Fields,Panel} from "./shared"
import {LeadActions,Qualification,ThreadLink} from "./lead"
import {Button} from "./ui/button"

type Submission=WebsitePayload|InstagramPayload

export function receiptText(r:Result){
  if(r.outcome==="queued" || r.qualification_pending)return "Pending · refresh the CRM before continuing"
  if(r.outcome==="conflict")return "Identity review required"
  return r.replay?"Duplicate recognized · existing receipt":"Enquiry applied"
}

function Inspection({id}:{id:string}){
  const lead=useRead("lead",{id})
  return <Data query={lead}>{l=><>
    {l.source_history.length>1 && <p className="text-success">Shared identity confirmed across channels</p>}
    <ThreadLink id={id}/><Qualification lead={l}/>
    <h3>Persisted actions</h3><LeadActions id={id}/>
  </>}</Data>
}

export function Simulator(){
  const [scenario,choose]=useState(Object.keys(presets)[0])
  const [channel,setChannel]=useState<Channel>("website")
  const [values,set]=useState<Record<string,string>>(()=>draft(scenario,channel))
  const [last,remember]=useState<Submission>()
  const [receipt,show]=useState<Result>()
  const [locked,lock]=useState(false)
  const [error,warn]=useState("")
  const [used]=useState(()=>new Set<string>())
  const web=useWrite("website"),ig=useWrite("instagram")
  const client=useQueryClient()
  const pending=web.isPending||ig.isPending
  const cross=scenario==="Cross-channel identity"
  function reset(next:string,source:Channel,pair?:string){
    setChannel(source);choose(next);set(draft(next,source,pair));lock(false);warn("")
  }
  async function send(replay=false){
    let body=last
    if(!replay){
      const raw=Object.fromEntries(Object.entries(values).filter(([,v])=>v.trim()).map(([k,v])=>[k,k==="consent"?v==="true":v.trim()]))
      const parsed=(channel==="website"?WebsitePayload:InstagramPayload).safeParse(raw)
      if(!parsed.success){warn("Check field · "+parsed.error.issues[0].path.join(" "));return}
      body=parsed.data
      if(channel==="website" && !body.email && !body.phone){warn("Provide an email or phone.");return}
      if(body.email&&!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(body.email)){warn("Check email format.");return}
      if("budget" in body && body.budget!=null && !/^\d{1,13}(\.\d{1,2})?$/.test(String(body.budget))){warn("Enter a nonnegative budget with up to two decimals.");return}
      const key=channel+":"+("submission_id" in body?body.submission_id:body.event_id)
      if(used.has(key)){warn("This ID is already used. Replay the original or create a new draft.");return}
      used.add(key);lock(true);remember(body)
    }
    if(!body)return
    warn("");show(undefined)
    try{
      const result="submission_id" in body?await web.mutateAsync({params:{},body}):await ig.mutateAsync({params:{},body})
      show(result)
      toast.message(receiptText(result))
    }catch{
      warn("No successful receipt. Check CRM and Human Review before replaying. Use a new draft to change the request.")
      void client.invalidateQueries()
    }
  }
  const fields=channel==="website"?["submission_id","name","company","location","budget","currency","timeline"]:["event_id","sender_id","username"]
  return <>
    <div className="notice">Synthetic inputs only. Submissions persist in CRM and may use Gemini quota. Delivery and bookings are simulated.</div>
    <div className="pair">
      <Panel title="New enquiry">
        <fieldset disabled={pending} className="stack">
          <div className="toolbar">
            <label className="field flex-1">Scenario<select value={scenario} onChange={e=>reset(e.target.value,channel)}>{Object.keys(presets).map(p=><option key={p}>{p}</option>)}</select></label>
            <label className="field">Channel<select value={channel} onChange={e=>reset(scenario,e.target.value as Channel,cross?values.email:undefined)}><option>website</option><option>instagram</option></select></label>
            <Button variant="outline" onClick={()=>reset(scenario,channel)}>New draft</Button>
          </div>
          {cross&&<p className="muted">Switch channels after submitting to keep the same email and generate a fresh event.</p>}
          <fieldset disabled={locked} className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            {[...fields,"email","phone","timestamp"].map(key=><label key={key} className="field capitalize">{key.replaceAll("_"," ")}
              <input name={key} value={values[key]??""} onChange={e=>set({...values,[key]:e.target.value})}/></label>)}
            {channel==="instagram"&&<label className="field">Event type<select value={values.event_type} onChange={e=>set({...values,event_type:e.target.value})}>{["dm","comment","lead_form"].map(s=><option key={s}>{s}</option>)}</select></label>}
            <label className="field">Consent<select value={values.consent} onChange={e=>set({...values,consent:e.target.value})}><option value="">Unspecified</option><option value="true">Granted</option><option value="false">Withdrawn</option></select></label>
            <label className="field sm:col-span-2">Customer message<textarea rows={4} maxLength={4000} value={values.message} onChange={e=>set({...values,message:e.target.value})}/></label>
          </fieldset>
        </fieldset>
        {error&&<p className="notice" role="alert">{error}</p>}
        <div className="toolbar">
          <Confirm label="Submit enquiry" detail={"Save this synthetic "+channel+" event? This can consume Gemini quota."} pending={pending} disabled={locked} run={()=>send()}/>
          {last&&<Confirm label="Replay last exact webhook" detail="Resend the unchanged event with its original ID and timestamp. An unprocessed event may use Gemini quota." pending={pending} run={()=>send(true)}/>}
        </div>
      </Panel>
      <Panel title="Last webhook result">
        {pending?<p role="status">Capturing and qualifying the enquiry…</p>:receipt?<><p>{receiptText(receipt)}</p><Fields values={receipt}/>
          {receipt.lead_id&&<Inspection id={receipt.lead_id}/>}</>:<p className="muted">The receipt, qualification and scheduled actions appear here after submission.</p>}
      </Panel>
    </div>
  </>
}
