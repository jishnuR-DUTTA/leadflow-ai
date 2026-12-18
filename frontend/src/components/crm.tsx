"use client"

import {useState} from "react"
import {useSearchParams} from "next/navigation"
import {useRows} from "./workspace"
import {Data,Panel,Grid,Tags,Blank} from "./shared"
import {LeadPanel} from "./lead"
import {matches,masked,percent,utc} from "@/lib/records"
import {Button} from "./ui/button"
import type {Lead} from "@/lib/generated"

export function CRM(){
  const leads=useRows("leads"), reviews=useRows("reviews",{resolved:"false"})
  const selected=useSearchParams().get("id")
  return <Data query={leads} stamp>{rows=><Data query={reviews}>{queue=>
    <Directory rows={rows} reviews={new Set(queue.map(r=>r.lead_id))} initial={selected}/>
  }</Data>}</Data>
}

function Directory({rows,reviews,initial}:{rows:Lead[];reviews:Set<string|null>;initial:string|null}){
  const [id,select]=useState(initial)
  const [f,set]=useState<Record<string,string>>({})
  const [sets,update]=useState<Record<string,string[]>>({})
  const field=(name:string,label:string,type="text",options?:string[])=>{
    const props={value:f[name]??"",onChange:(e:React.ChangeEvent<HTMLSelectElement|HTMLInputElement>)=>set({...f,[name]:e.target.value})}
    return <label className="field flex-1" key={name}>{label}{options?<select {...props}><option value="">Any</option>{options.map(s=><option key={s}>{s}</option>)}</select>:
      <input {...props} type={type} min={type==="number"?0:undefined} max={type==="number"?100:undefined}/>}</label>
  }
  function choices(label:string,items:string[]){
    const chosen=sets[label]??[]
    return <fieldset className="flex flex-wrap gap-3 text-xs"><legend className="mb-2 text-muted-foreground">{label}</legend>
      {items.map(item=><label className="flex items-center gap-1" key={item}><input type="checkbox" checked={chosen.includes(item)}
        onChange={()=>update({...sets,[label]:chosen.includes(item)?chosen.filter(s=>s!==item):[...chosen,item]})}/>{item}</label>)}</fieldset>
  }
  function range(value:number|null|undefined,key:string) {
    const low=Number(f[key+"Min"]||0),high=Number(f[key+"Max"]||100)
    return (low===0&&high===100) || (value!=null && low<=value && value<=high)
  }
  const allowed=(label:string,value:string)=>!sets[label]?.length || sets[label].includes(value)
  const filtered=rows.filter(l=>{
    const date=utc(l.created_at).slice(0,10)
    return matches(l,f.search??"") && allowed("Grade",l.classification??"Unclassified") && allowed("Status",l.status)
      && (!sets.Source?.length || [...l.source_history,l.source].some(s=>allowed("Source",s)))
      && range(l.score,"score") && range(l.confidence==null?null:l.confidence*100,"confidence")
      && (!f.from||date>=f.from)&&(!f.to||date<=f.to)&&(!f.opt||l.opted_out===(f.opt==="Yes"))
      && (!f.review||reviews.has(l.id)===(f.review==="Yes"))
  }).sort((a,b)=>f.order==="Score"?(b.score??-1)-(a.score??-1):f.order==="Name"?(a.name??"").localeCompare(b.name??""):
    Date.parse(f.order==="Created"?b.created_at:b.updated_at)-Date.parse(f.order==="Created"?a.created_at:a.updated_at))
  const active=filtered.find(l=>l.id===id)
  return <>
    <Panel>
      <div className="grid items-end gap-3 sm:grid-cols-[1fr_145px_auto]">
        {field("search","Search name, company, email, phone, sender or ID")}
        {field("order","Sort by","",["Updated","Created","Score","Name"])}
        <Button variant="outline" onClick={()=>{set({});update({})}}>Reset</Button>
      </div>
      <details><summary>Filter leads</summary><div className="stack">
        {choices("Grade",["Hot","Warm","Cold","Unclassified"])}{choices("Source",["website","instagram"])}
        {choices("Status",Array.from(new Set(rows.map(l=>l.status))))}
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {field("scoreMin","Minimum score","number")}{field("scoreMax","Maximum score","number")}
          {field("confidenceMin","Min confidence %","number")}{field("confidenceMax","Max confidence %","number")}
          {field("from","Created from UTC","date")}{field("to","Through UTC","date")}
          {field("opt","Opted out","",["Yes","No"])}{field("review","Open review","",["Yes","No"])}
        </div>
      </div></details>
      <p className="muted">{filtered.length} of {rows.length} leads · Select a customer to inspect their record.</p>
      {filtered.length?<Grid key={JSON.stringify([sets,f])} headers={["Customer","Grade","Score","Confidence","Status","Source","Company","Contact","Updated UTC","Owner","Requirement","Budget","Timeline","Lead ID"]}
        rows={filtered.map(l=>{
          const facts=l.qualification?.facts
          const budget=l.budget??[...new Set([facts?.budget_min,facts?.budget_max].filter(v=>v!=null))].join(" – ")
          return [<button key={l.id} className="jump min-w-24" aria-pressed={active===l} onClick={()=>{select(l.id);document.getElementById("detail")?.scrollIntoView()}}>{l.name??l.id.slice(0,8)}</button>,
          <Tags key="grade" items={[l.classification??"Unclassified"]}/>,l.score,percent(l.confidence),l.status,l.source,l.company??facts?.company,masked(l),utc(l.updated_at),l.owner,
          facts?.requirement??l.requirement,budget?[l.currency??facts?.currency,budget].join(" "):"—",l.timeline??facts?.timeline,l.id]
        })}/>:<Blank>Change the search or filters.</Blank>}
    </Panel>
    <div id="detail">{active && <LeadPanel key={active.id} id={active.id}/>}</div>
  </>
}
