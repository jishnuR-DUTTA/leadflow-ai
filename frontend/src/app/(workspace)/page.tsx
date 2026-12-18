import { requirePage } from "@/server/session"
import { benchmark } from "@/server/benchmarks"
import { Overview } from "@/components/overview"

export default async function Page() {
  await requirePage()
  const run = await benchmark("full")
  return <Overview evaluation={run ? {accuracy:run.v2.classification.accuracy,
    hot:run.v2.classification.per_class.Hot.recall, routing:run.v2.checks.routing.rate,
    size:run.cases.v2.length,eligible:run.v2.classification.applicable} : null}/>
}
