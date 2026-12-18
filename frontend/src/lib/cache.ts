import type { QueryClient } from "@tanstack/react-query"

export function clearSession(client: QueryClient) {
  client.clear()
}
