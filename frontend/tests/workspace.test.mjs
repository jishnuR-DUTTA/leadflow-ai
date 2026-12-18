import {test} from "node:test"
import assert from "node:assert/strict"
import {spawnSync} from "node:child_process"
import {readFileSync} from "node:fs"
import {allPages,totals,masked,matches,bookingOptions,canRetry,percent} from "../src/lib/records.ts"
import {draft,presets} from "../src/lib/scenarios.ts"
import {quality,latency,grades,stages} from "../src/lib/preview.ts"

test("totals include every page, distinct reviewed leads and ungraded records",async()=>{
  const data=Array.from({length:401},(_,i)=>({id:String(i),classification:i===400?"Hot":null,reviews:i===0?2:0,bookings:0,pending:1,failed:0}))
  const rows=await allPages(async offset=>data.slice(offset,offset+200),200)
  assert.deepEqual(totals(rows),{"Total leads":401,Hot:1,Warm:0,Cold:0,"Needs review":1,Booked:0,Pending:401,Failed:0})
  await assert.rejects(allPages(async()=>[data[0]],1),/pagination/)
  assert.equal(percent(null),"—")
})
test("search uses supplied identifiers while contact summaries are masked",()=>{
  const l={email:"store@example.org",phone:"+12345678901",source_ids:{instagram:"demo123"}}
  assert.ok(matches(l,"DEMO123")&&matches(l,"@example"))
  assert.doesNotMatch(masked(l),/store|example|12345/)
})
test("all presets support fresh identifiers and paired cross-channel contacts",()=>{
  assert.equal(Object.keys(presets).length,10)
  for(const scenario of Object.keys(presets)){
    const a=draft(scenario,"website"), b=draft(scenario,"instagram",a.email)
    assert.equal(a.email,b.email)
    assert.notEqual(a.submission_id,b.event_id)
    assert.ok(a.message&&b.message&&b.sender_id)
  }
})
test("offer commands are bound to the active thread and stage",()=>{
  const a={channel:"website",conversation_id:"a",stage:"awaiting_selection",slots:["2030-01-01T00:00:00Z"]}
  assert.equal(bookingOptions(a,"website","a")[0][1],"Slot 1")
  assert.deepEqual(bookingOptions(a,"instagram","a"),[])
  assert.deepEqual(bookingOptions(a,"website","b"),[])
  assert.deepEqual(bookingOptions({...a,stage:"booked"},"website","a").map(x=>x[1]),["cancel booking","reschedule"])
})
test("blocked, deferred and exhausted queue items cannot retry",()=>{
  const head={retryable:true,status:"pending",attempts:1,max_attempts:2}
  assert.ok(canRetry(head,0))
  for(const patch of [{retryable:false},{attempts:2},{status:"blocked"},{next_retry:"2030-01-01"}])
    assert.equal(canRetry({...head,...patch},0),false)
})
test("server projection and chart series match the stored paired runs",()=>{
  const result=spawnSync(process.execPath,["--conditions=react-server","--experimental-strip-types","--input-type=module","-e",
    'import {benchmark} from "./src/server/benchmarks.ts";console.log(JSON.stringify([await benchmark("full"),await benchmark("pilot")]))'],{encoding:"utf8"})
  assert.equal(result.status,0)
  const [full,pilot]=JSON.parse(result.stdout)
  for(const k of ["v1","v2"]){
    assert.equal(pilot.cases[k].length,5)
    assert.equal(full.cases[k].length,50)
    const m=full[k], c=m.classification
    assert.deepEqual(quality.map(row=>row[k.toUpperCase()]),[c.accuracy,c.per_class.Hot.recall,m.extraction.all.rate,m.checks.routing.rate].map(x=>Number((100*x).toFixed(2))))
    const cases=JSON.parse(readFileSync("../evaluation/runs/"+full.id+"/"+k+"/comparisons.json","utf8"))
    const times=cases.map(r=>r.actual.steps.reduce((sum,s)=>sum+s.ingress_ms+s.worker_ms,0)/1000).sort((a,b)=>a-b)
    for(const row of latency){
      const p=Number(row.name.slice(1))
      const t=p===50?(times[24]+times[25])/2:times[Math.ceil(times.length*p/100)-1]
      assert.equal(row[k.toUpperCase()],Number(t.toFixed(2)),k+row.name)
    }
  }
  const c=full.v2.classification
  const counts=c.columns.map((_,j)=>c.matrix.reduce((total,row)=>total+row[j],0))
  assert.deepEqual(grades.map(g=>g.count),counts)
  assert.deepEqual(stages.map(g=>g.count),[full.cases.v2.length,c.applicable,c.applicable-c.missing,counts[0]])
})
