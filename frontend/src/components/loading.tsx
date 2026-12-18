import { Skeleton } from "@/components/ui/skeleton"

export default function Loading() {
  return <div role="status" className="grid gap-4">
    <span className="sr-only">Loading workspace</span>
    <Skeleton className="h-8 w-48" />
    <Skeleton className="h-72" />
  </div>
}
