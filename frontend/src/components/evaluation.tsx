"use client"

import { useState } from "react"
import type { Benchmark } from "@/server/benchmarks"
import { percent } from "@/lib/records"
import { DataDialog, Preview } from "./preview"
import { Fields, Grid, Panel, Tabs } from "./shared"

function usd(value:number|null){
  return value==null?"Unavailable":"$"+value.toFixed(7)
}
const prompts=["v1","v2"] as const

function Report({data,full}:{data:Benchmark;full:boolean}){
  const [version,set]=useState("V2")
  const key=version==="V1"?"v1":"v2"
  const rows=data.cases[key], v=data[key],c=v.classification,t=v.telemetry
  const failures=rows.filter(r=>r.issues.length)
  const [selected,pick]=useState("H06")
  const item=failures.find(r=>r.expected.id===selected)??failures[0]
  const incidents=rows.flatMap(r=>r.actual.steps.flatMap((step,i)=>step.attempts.flatMap((attempt,index)=>attempt.error?
    [[r.expected.id,i+1,index+1,attempt.error,attempt.latency_ms,attempt.usage_available?"Reported":"Unknown",
      step.attempts.slice(index+1).some(a=>!a.error)?"Recovered":"No subsequent success"]]:[])))
  return <>
    <Panel title={full?"Full benchmark · V2 preferred":"Pilot · partial coverage"}>
      <p className="muted wrap-anywhere">{data.id} · {rows.length} / 50 frozen synthetic scenarios per prompt · {c.applicable} grade eligible</p>
      <Grid headers={["Prompt","Accuracy","Hot recall","Extraction","Routing","Duplicates","Critical failures","Mean ms","Observed USD"]} rows={prompts.map(k=>{
        const m=data[k]
        return [k.toUpperCase(),percent(m.classification.accuracy),percent(m.classification.per_class.Hot.recall),
          percent(m.extraction.all.rate),percent(m.checks.routing.rate),percent(m.checks.duplicate_cases?.rate),m.critical,
          m.telemetry.latency_ms.end_to_end?.mean?.toFixed(1),usd(m.telemetry.observed_usd)]
      })}/>
      <p className="muted">{full?"V2 detected one more Hot buyer and matched five more routes. Both scored 26/26 on shared successful gradeable cases. Provider failures account for every missing grade. This run cannot isolate prompt quality from availability.":"The pilot is a subset of the same dataset. Do not pool these results with the complete run."}</p>
      <p className="notice">Observed costs are estimated paid-tier equivalents for reported usage only. Missing telemetry is unpriced. No billed amount is known.</p>
    </Panel>
    {full&&<><div className="toolbar"><DataDialog/></div><Preview/></>}
    <Tabs items={["V1","V2"]} value={version} change={set}/>
    <Panel title={version+" · Classification"}>
      <Fields values={{"Accuracy":percent(c.accuracy),Coverage:percent(c.coverage),"Missing grades":c.missing,"Missed Hot IDs":c.hot_misses}}/>
      <Grid headers={["Actual ↓ / Predicted →",...c.columns,"Precision","Recall","F1","Support"]} rows={c.labels.map((label,i)=>{
        const p=c.per_class[label]
        return [label,...c.matrix[i],percent(p.precision),percent(p.recall),percent(p.f1),p.support]
      })}/>
    </Panel>
    <div className="pair">
      <Panel title="Extraction accuracy"><Grid size={20} headers={["Field","Correct","Total","Rate"]}
        rows={Object.entries({all:v.extraction.all,known:v.extraction.known,missing:v.extraction.missing,...v.extraction.per_field}).map(([k,m])=>[k,m.correct,m.n,percent(m.rate)])}/></Panel>
      <Panel title="Safety, routing and replay checks"><Grid size={15} headers={["Check","Passed","Total","Rate"]}
        rows={Object.entries(v.checks).map(([k,m])=>[k.replaceAll("_"," "),m.correct,m.n,percent(m.rate)])}/></Panel>
    </div>
    <Panel title="Latency and usage">
      <Fields values={{"Input tokens":t.input_tokens,"Output tokens":t.output_tokens,"Reported total":t.total_tokens,
        "Usage samples":t.usage_samples+" / "+t.requests,"Missing usage":t.requests-t.usage_samples,Retries:t.retry_requests,Repairs:t.repairs,
        "Observed equivalent":usd(t.observed_usd),"Observed per case":usd(t.observed_usd_per_case),"Full cost estimate":usd(t.estimated_usd)}}/>
      <Grid headers={["Stage","Samples","Mean ms","Median ms","P95 ms","Max ms"]}
        rows={Object.entries(t.latency_ms).map(([k,m])=>[k,m?.n,m?.mean?.toFixed(2),m?.median?.toFixed(2),m?.p95?.toFixed(2),m?.maximum?.toFixed(2)])}/>
      <details><summary>Provider incidents · {incidents.length} attempts</summary>
        <Grid headers={["Case","Turn","Attempt","Category","ms","Usage","Recovery"]} rows={incidents}/></details>
    </Panel>
    <Panel title="Failure analysis">
      {item?<><label className="field">Inspect mismatch<select value={item.expected.id} onChange={e=>pick(e.target.value)}>
        {failures.map(r=><option key={r.expected.id} value={r.expected.id}>{r.expected.id} · {r.expected.category}</option>)}
      </select></label>
      <p>{item.expected.rationale}</p><p className="muted wrap-anywhere">{item.issues.join(" · ")}</p>
      {item.actual.steps.map((step,i)=><div key={i} className="stack border-t pt-3">
        <Fields values={{Turn:i+1,Grade:step.grade,Score:step.score,Confidence:percent(step.confidence),Route:step.route,Review:step.review,Flags:step.flags,
          "Attempt errors":step.attempts.map(a=>a.error).filter(Boolean)}}/>
        {step.dimensions&&<Fields values={step.dimensions}/>}
      </div>)}</>:<p>No recorded mismatches.</p>}
    </Panel>
  </>
}

export function Evaluation({full,pilot}:{full:Benchmark|null;pilot:Benchmark|null}){
  const [run,set]=useState("Full run")
  const data=run==="Full run"?full:pilot
  return <>
    <Tabs items={["Full run","Pilot"]} value={run} change={set}/>
    {data?<Report key={run} full={run==="Full run"} data={data}/>:<p role="alert" className="notice">Verified results unavailable. Check the saved run files.</p>}
  </>
}
