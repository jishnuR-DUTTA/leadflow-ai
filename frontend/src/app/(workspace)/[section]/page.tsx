import { requirePage } from "@/server/session"
import { notFound } from "next/navigation"
import { routes, routeFor } from "@/lib/routes"
import { Header } from "@/components/shared"
import { CRM } from "@/components/crm"
import { Simulator } from "@/components/simulator"
import { Bookings, Conversations } from "@/components/threads"
import { Reviews, Monitoring } from "@/components/operations"
import { Evaluation } from "@/components/evaluation"
import { benchmark } from "@/server/benchmarks"

export const dynamicParams = false
export function generateStaticParams() {
  return routes.slice(1).map(({ path }) => ({ section: path.slice(1) }))
}

type Props = { params: Promise<{ section: string }> }

export async function generateMetadata({ params }: Props) {
  return { title: routeFor("/" + (await params).section)?.title }
}

async function Results() {
  const [full,pilot]=await Promise.all([benchmark("full"),benchmark("pilot")])
  return <Evaluation full={full} pilot={pilot}/>
}

const screens = { "/leads":CRM, "/simulator":Simulator, "/bookings":Bookings,
  "/conversations":Conversations, "/human-review":Reviews, "/monitoring":Monitoring, "/evaluation":Results }

export default async function Section({ params }: Props) {
  const route = routeFor("/" + (await params).section)
  if (!route || route.path==="/") notFound()
  await requirePage()
  const Screen=screens[route.path]
  return <>
    <Header title={route.title} description={route.detail}/>
    <div className="stack"><Screen/></div>
  </>
}
