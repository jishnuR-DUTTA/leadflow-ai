import { requirePage } from "@/server/session"
import { WorkspaceProvider } from "@/components/workspace"
import { AppShell } from "@/components/shell"

export default async function Layout({ children }: { children: React.ReactNode }) {
  const session = await requirePage()
  return <WorkspaceProvider key={session.scope} {...session}>
    <AppShell>{children}</AppShell>
  </WorkspaceProvider>
}
