"""One short-lived read cache per authenticated Streamlit session."""

import time

import httpx

from dashboard.config import Config


class APIError(Exception):
    def __init__(self, status=0):
        self.status = status
        super().__init__(
            {
                0: "API unavailable or timed out. Check the server and refresh before resubmitting.",
                401: "The API rejected this credential. Check the configured scope.",
                403: "This operation is disabled or forbidden.",
                404: "Record unavailable. Refresh the list.",
                409: "Conflict or ineligible operation. Check the latest record, consent and retry state.",
                413: "Request too large.",
                415: "JSON required.",
                422: "Check the fields, identifiers and timestamps.",
                429: "Rate limited. Wait a minute before refreshing.",
                502: "Invalid or incomplete API response.",
            }.get(
                status,
                "The backend could not complete the operation. Refresh to verify its state.",
            )
        )


class Client:
    def __init__(self, cfg: Config, cache=None, transport=None):
        self.cfg = cfg
        self.cache = cache if cache is not None else {}
        self.transport = transport

    def clear(self):
        self.cache.clear()

    def request(self, path, *, body=None, params=None, method="GET", expected=dict):
        if not path.startswith("/") or "//" in path or ".." in path or "?" in path:
            raise APIError(403)
        hook = path in ("/webhooks/website", "/webhooks/instagram")
        key = (self.cfg.webhook_key if hook else self.cfg.crm_key).get_secret_value()
        if path != "/health" and not key:
            raise APIError(401)
        headers = {} if path == "/health" else {"X-API-Key": key}
        tag = (path, tuple(sorted((params or {}).items())))
        if method == "GET" and tag in self.cache:
            when, value = self.cache[tag]
            if time.monotonic() - when < 25:
                return value
        if method != "GET":
            self.clear()
        try:
            with httpx.Client(
                timeout=httpx.Timeout(self.cfg.dashboard_timeout, connect=5),
                trust_env=False,
                follow_redirects=False,
                transport=self.transport,
            ) as http:
                response = http.request(
                    method,
                    self.cfg.api_url + path,
                    params=params,
                    headers=headers,
                    json=body,
                )
            if not 200 <= response.status_code < 300:
                if response.status_code == 401:
                    self.clear()
                raise APIError(response.status_code)
            data = response.json()
        except httpx.HTTPError:
            raise APIError() from None
        except (ValueError, TypeError):
            raise APIError(502) from None
        if not isinstance(data, expected) or (
            expected is list and any(not isinstance(row, dict) for row in data)
        ):
            raise APIError(502)
        if method == "GET":
            if len(self.cache) >= 100:
                self.clear()
            self.cache[tag] = (time.monotonic(), data)
        return data

    def post(self, path, body=None, **params):
        return self.request(path, body=body, params=params, method="POST")

    def rows(self, path, size=100, **filters):
        items = []
        seen = set()
        for n in range(1000):
            batch = self.request(
                path, params=dict(filters, limit=size, offset=n * size), expected=list
            )
            for row in batch:
                key = row.get("id") or row.get("error_id") or row.get("action_id")
                if not key or key in seen:
                    self.clear()
                    raise APIError(502)
                seen.add(key)
            items.extend(batch)
            if len(batch) < size:
                return items
        raise APIError(502)
