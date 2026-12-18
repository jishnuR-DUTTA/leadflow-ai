import { redirect } from "next/navigation"
import { current } from "@/server/session"
import { Login } from "@/components/login"

export const metadata = { title: "Operator login" }

export default async function LoginPage() {
  if (await current().catch(() => null)) redirect("/")
  return <Login />
}
