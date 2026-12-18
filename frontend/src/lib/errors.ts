const messages: Record<number, string> = {
  400: "Invalid request.",
  401: "Access denied. Please sign in again.",
  403: "This operation is not permitted.",
  404: "Resource not found.",
  405: "Method not allowed.",
  409: "Conflict. Check the current record before continuing.",
  413: "The request is too large.",
  415: "Expected JSON.",
  422: "Check the supplied fields.",
  429: "Too many requests. Wait before trying again.",
  500: "An internal error occurred.",
  502: "Unexpected backend response.",
  503: "Service unavailable. Check the server configuration or try later.",
  504: "The backend timed out. Verify the outcome before trying again.",
}

export class ApiError extends Error {
  constructor(readonly status: number) {
    super(messages[status] ?? messages[500])
  }
}
