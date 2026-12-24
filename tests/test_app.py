import json
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app import ai, db, main, seed, service


@pytest.fixture
def con(tmp_path, monkeypatch):
    monkeypatch.setenv("EXPORT_DB", str(tmp_path / "t.db"))
    main._failures.clear()
    db.init()
    c = db.connect()
    with db.tx(c):
        seed.seed(c)
    yield c
    c.close()


def client(email=None):
    c = TestClient(main.app)
    if email:
        assert c.post("/api/login", json={"email": email, "password": "demo1234"}).status_code == 200
    return c


def propose(con, action, entity, rid=None, data=None):
    with db.tx(con):
        return service.propose(con, 1, action, entity, rid, data, "سبب")


def count(con, t):
    return con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]


def test_auth_and_roles(con):
    assert client().get("/api/r/customers").status_code == 401
    assert client().post("/api/setup", json={"name": "x", "email": "x@x", "password": "12345678"}).status_code == 403
    s = client("sales@example.com")
    assert s.post("/api/r/customers", json={"name": "جديد"}).status_code == 200
    assert s.post("/api/r/payments", json={}).status_code == 403
    assert s.post("/api/r/employees", json={}).status_code == 403
    assert s.delete("/api/r/customers/1").status_code == 403
    assert s.get("/api/audit").status_code == 403
    assert "password" not in s.get("/api/r/employees").text


def test_login_is_throttled(con):
    c = client()
    codes = [c.post("/api/login", json={"email": "admin@example.com", "password": "no"}).status_code for _ in range(9)]
    assert codes == [401] * 8 + [429]


def test_deactivated_employee_is_logged_out_and_last_admin_stays(con):
    a, s = client("admin@example.com"), client("sales@example.com")
    assert a.put("/api/r/employees/2", json={"active": False}).status_code == 200
    assert s.get("/api/overview").status_code == 401
    assert a.put("/api/r/employees/1", json={"active": False}).status_code == 400
    assert a.delete("/api/r/employees/1").status_code in (400, 409)


def test_money_and_payment_rules(con):
    inv = service.get(con, "invoices", 1)
    assert (inv["amount"], inv["paid"], inv["balance"]) == (18500, 5000, 13500)
    a = client("admin@example.com")
    pay = {"invoice_id": 1, "paid_on": "2026-01-01"}
    assert a.post("/api/r/payments", json={**pay, "amount": 13500.01}).status_code == 400
    assert a.post("/api/r/payments", json={**pay, "amount": -5}).status_code == 400
    assert a.put("/api/r/invoices/1", json={"status": "cancelled"}).status_code == 400
    assert a.post("/api/r/payments", json={**pay, "amount": "13500"}).status_code == 200
    assert service.get(con, "invoices", 1)["balance"] == 0
    assert a.post("/api/r/quotes/1/convert").status_code == 409
    assert a.post("/api/r/orders/1/invoice").status_code == 409
    assert a.delete("/api/r/products/1").status_code == 409


def test_proposal_changes_nothing_until_admin_approves(con):
    before = count(con, "tasks")
    pid = propose(con, "create", "tasks", data={"title": "متابعة"})
    assert count(con, "tasks") == before
    assert client("sales@example.com").post(f"/api/proposals/{pid}/approve").status_code == 403
    a = client("admin@example.com")
    assert a.post(f"/api/proposals/{pid}/approve").status_code == 200
    assert count(con, "tasks") == before + 1
    assert a.post(f"/api/proposals/{pid}/approve").status_code == 409
    assert count(con, "tasks") == before + 1
    rejected = propose(con, "create", "tasks", data={"title": "لا"})
    assert a.post(f"/api/proposals/{rejected}/reject", json={"note": "غير لازم"}).status_code == 200
    assert count(con, "tasks") == before + 1


def test_linked_proposals_must_be_approved_in_order(con):
    p1 = propose(con, "create", "customers", data={"name": "عميل من استفسار"})
    p2 = propose(con, "create", "quotes", data={"customer_id": f"@P{p1}", "items": [{"product_id": 1, "qty": 3, "unit_price": 6.5}]})
    a = client("admin@example.com")
    assert a.post(f"/api/proposals/{p2}/approve").status_code == 409
    cid = a.post(f"/api/proposals/{p1}/approve").json()["result_id"]
    qid = a.post(f"/api/proposals/{p2}/approve").json()["result_id"]
    q = service.get(con, "quotes", qid)
    assert (q["customer_id"], q["total"]) == (cid, 19.5)


def test_stale_proposal_is_refused(con):
    a = client("admin@example.com")
    p1 = propose(con, "update", "products", 1, {"price": 7})
    p2 = propose(con, "convert_quote", "quotes", 2)
    a.put("/api/r/products/1", json={"price": 9})
    a.put("/api/r/quotes/2", json={"items": [{"product_id": 2, "qty": 1, "unit_price": 1}]})
    assert a.post(f"/api/proposals/{p1}/approve").status_code == 409
    assert a.post(f"/api/proposals/{p2}/approve").status_code == 409
    assert service.get(con, "products", 1)["price"] == 9


def test_ai_cannot_propose_employee_changes_or_bad_data(con):
    for args in (("update", "employees", 2, {"role": "admin"}), ("create", "customers", None, {"name": ""}),
                 ("create", "customers", None, {"name": "x", "company_id": 999}), ("create", "customers", None, {"nope": 1})):
        with pytest.raises(service.AppError):
            propose(con, *args)


class Block(SimpleNamespace):
    def to_dict(self, mode="json"):
        return dict(vars(self))


class FakeClaude:
    def __init__(self, *responses):
        self.responses, self.calls = list(responses), []
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=self.create))

    def create(self, **kw):
        self.calls.append(json.loads(json.dumps(kw["messages"])))
        stop, blocks = self.responses.pop(0)
        return SimpleNamespace(stop_reason=stop, content=blocks)


def test_ai_loop_queues_proposal_and_reports_tool_errors(con):
    before, user = count(con, "tasks"), con.execute("SELECT * FROM employees WHERE id=2").fetchone()
    tool = lambda i, data: Block(type="tool_use", id=i, name="propose_action", input={
        "action": "create", "entity": "tasks", "reason": "متابعة", "data": data})
    fake = FakeClaude(("tool_use", [tool("a", {"title": "اتصال"}), tool("b", {"title": ""})]),
                      ("end_turn", [Block(type="text", text="جهزت مهمة")]),
                      ("end_turn", [Block(type="text", text="تمام")]))
    r = ai.chat(con, user, "تابع العميل", fake)
    assert r["text"] == "جهزت مهمة" and len(r["proposals"]) == 1
    assert [x["is_error"] for x in fake.calls[1][-1]["content"]] == [False, True]
    assert count(con, "tasks") == before
    ai.chat(con, user, "شكرا", fake)
    assert fake.calls[2][:len(fake.calls[1])] == fake.calls[1]  # history is append-only
    assert len(ai.transcript(con, 2)) == 4


def test_ai_does_not_run_tools_from_an_interrupted_reply(con):
    user = con.execute("SELECT * FROM employees WHERE id=1").fetchone()
    fake = FakeClaude(("max_tokens", [Block(type="tool_use", id="a", name="propose_action", input={
        "action": "create", "entity": "tasks", "reason": "x", "data": {"title": "x"}})]))
    with pytest.raises(service.AppError):
        ai.chat(con, user, "x", fake)
    assert count(con, "proposals") == 0
    assert json.loads(con.execute("SELECT messages FROM conversations").fetchone()[0]) == []


def test_missing_key_gives_clear_error(con, monkeypatch, tmp_path):
    for k in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("HOME", str(tmp_path))
    r = client("admin@example.com").post("/api/chat", json={"text": "مرحبا"})
    assert r.status_code == 503 and "Claude API" in r.json()["ar"]


def test_overview(con):
    o = client("admin@example.com").get("/api/overview").json()
    assert o["owed"] == {"USD": 13500}
    assert [len(o[k]) for k in ("overdue_invoices", "late_shipments", "missing_docs", "overdue_tasks")] == [1, 1, 1, 1]


def test_settings_are_admin_only_and_validated(con):
    a, s = client("admin@example.com"), client("sales@example.com")
    assert s.get("/api/settings").status_code == 403
    assert s.put("/api/settings", json={"name": "x"}).status_code == 403
    assert a.put("/api/settings", json={"name": "شركتي", "logo": "data:image/png;base64,iVBORw0KGgo="}).status_code == 200
    for bad in ("data:image/svg+xml;base64,AAAA", "https://example.com/x.png", "data:image/png;base64," + "A" * 700_001):
        assert a.put("/api/settings", json={"logo": bad}).status_code == 400
    assert a.get("/api/settings").json()["logo"].startswith("data:image/png")
    assert s.get("/api/print/quotes/1").json()["seller"]["name"] == "شركتي"


def test_printed_quote(con):
    a = client("admin@example.com")
    a.put("/api/r/quotes/1", json={"notes": "سر داخلي"})
    r = a.get("/api/print/quotes/1")
    d = r.json()
    assert "سر داخلي" not in r.text
    assert (d["number"], d["total"], sum(i["total"] for i in d["items"])) == ("Q-0001", 18500, 18500)
    assert (d["items"][0]["ar"], d["items"][0]["tr"]) == ("زيت زيتون", "Zeytinyağı")
    assert client().get("/api/print/quotes/1").status_code == 401
    assert a.get("/api/print/employees/1").status_code == 404


def test_printed_invoice_lists_order_lines_only_when_they_add_up(con):
    a = client("admin@example.com")
    d = a.get("/api/print/invoices/1").json()
    assert (len(d["items"]), d["paid"], d["balance"], d["order"]) == (2, 5000, 13500, "S-0001")
    a.put("/api/r/invoices/1", json={"amount": 9000})
    d = a.get("/api/print/invoices/1").json()
    assert (d["items"], d["total"], d["balance"]) == ([], 9000, 4000)
