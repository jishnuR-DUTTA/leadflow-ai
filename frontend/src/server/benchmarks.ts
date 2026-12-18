import "server-only"
import { readFile } from "node:fs/promises"
import { createHash } from "node:crypto"
import { join } from "node:path"
import { z } from "zod"

// Neither file names nor run IDs come from request input.
const runs = {
  full: ["1e73ef0f0d7b403c9197630c621a49f0","a84cd3392fddaea8c5064daa893481d455dbaedeed00b8a4161c8e3e2b43da04","3954de43408a153bae188e107901f988232daf62efa7af6f86502e14db39c3fe","7d14112d8d62e2e8b3ae371c8cfa5fc08b07e2e84ef5d5cfaf8b4d5ebf3d18fc"],
  pilot:["569e3eb7618344d69386e4829e38239e","d12ba183bc88f4f46e6746dd7f1a0d4f4bcda84e7d2f66b05c754bcc427030a2","f004bae0f0880fe2e546192f12ecceee75aff7a4bad63c638f5d432e0bb94ce6","19f8e41ef209694d4b91c04147b147f9db58717ebf197ee238f82d9c2b680956"],
}
const n=z.number(), maybe=n.nullable(), s=z.string()
const rate=z.object({n, correct:n,rate:maybe})
const byClass=z.object({precision:maybe,recall:maybe,f1:maybe,support:n})
const stats=z.object({n,mean:maybe,median:maybe,p95:maybe,maximum:maybe})
const variant=z.object({
  classification:z.object({applicable:n,missing:n,coverage:maybe,accuracy:maybe,matrix:n.array().array(),
    labels:s.array(),columns:s.array(),hot_misses:s.array(),per_class:z.record(s,byClass)}),
  checks:z.record(s,rate), critical:z.record(s,z.unknown()).transform(x=>Object.keys(x).length),
  extraction:z.object({all:rate,known:rate,missing:rate,per_field:z.record(s,rate)}),
  telemetry:z.object({input_tokens:maybe,output_tokens:maybe,total_tokens:maybe,requests:n,usage_samples:n,
    observed_usd:maybe,observed_usd_per_case:maybe,estimated_usd:maybe,retry_requests:n,repairs:n,
    latency_ms:z.record(s,stats.nullable())}),
})
const cases=z.array(z.object({
  expected:z.object({id:s,rationale:s,category:s}),
  issues:s.array(),
  actual:z.object({steps:z.array(z.object({
    grade:s.nullable(),score:maybe,route:s.nullable(),flags:s.array(),confidence:maybe,review:z.boolean(),
    dimensions:z.record(s,n).nullable(),attempts:z.array(z.object({error:s.nullish(),latency_ms:maybe,
      retry_count:n,usage_available:z.boolean().optional(),validation:s.nullish()})),
  }))}),
}))
async function read(run:keyof typeof runs,index:1|2|3){
  const info=runs[run]
  const path=join(process.cwd(),"..","evaluation","runs",info[0],["","summary.json","v1/comparisons.json","v2/comparisons.json"][index])
  const text=(await readFile(path,"utf8")).replace(/\r\n/g,"\n")
  if(createHash("sha256").update(text).digest("hex")!==info[index])throw Error("Unverified results")
  return JSON.parse(text) as unknown
}

export async function benchmark(run:keyof typeof runs){
  try{
    const summary=z.object({variants:z.object({v1:variant,v2:variant})}).parse(await read(run,1))
    const [v1,v2]=await Promise.all(([2,3] as const).map(async i=>cases.parse(await read(run,i))))
    if(v1.length!==v2.length || v1.some((item,i)=>item.expected.id!==v2[i].expected.id))return null
    return {id:runs[run][0],...summary.variants,cases:{v1,v2}}
  }catch{return null}
}
export type Benchmark=NonNullable<Awaited<ReturnType<typeof benchmark>>>
