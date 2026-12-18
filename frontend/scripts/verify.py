"""Read-only verification. Run with python -m frontend.scripts.verify."""
import getpass

import httpx


def check(ok, label):
    if not ok:
        raise SystemExit("FAIL " + label)
    print("PASS", label)


def verify(password, origin="http://127.0.0.1:3000"):
    with httpx.Client(
        base_url=origin, headers={"Origin": origin, "X-LeadFlow-Request": "1"},
        trust_env=False, timeout=35, follow_redirects=False,
    ) as client:
        check(client.get("/api/backend/leads").status_code == 401, "unauthenticated API")
        check(client.get("/leads").status_code == 307, "protected navigation")
        auth = client.post("/api/auth/login", json={"password": password})
        check(auth.status_code == 200, "operator login and CRM check")
        client.headers["X-LeadFlow-Session"] = auth.json()["scope"]

        def read(name, **query):
            response = client.get("/api/backend/" + name, params=query)
            check(response.status_code == 200, name + " HTTP " + str(response.status_code))
            return response.json()

        try:
            check(read("health") == {"status": "ok"}, "FastAPI liveness")
            first = read("leads", limit=1, offset=0)
            second = read("leads", limit=1, offset=1)
            check(len(first) == len(second) == 1 and first[0]["id"] != second[0]["id"],
                  "two distinct single-item pages")
            selected = next((lead for lead in first + second
                             if (lead.get("email") or "").lower().endswith("@example.org")), None)
            check(selected is not None, "synthetic record on one of the two pages")
            lead_id = selected["id"]
            detail = read("lead", id=lead_id)
            check(detail["id"] == lead_id, "matching detail")
            history = read("activities", id=lead_id)
            check(history and all(r["lead_id"] == lead_id for r in history), "matching activity history")
        finally:
            check(client.post("/api/auth/logout", json={}).status_code == 200, "signed out")
            check(client.get("/api/backend/health").status_code == 401, "access removed")


if __name__ == "__main__":
    verify(getpass.getpass("Operator passphrase: "))
