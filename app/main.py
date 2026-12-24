import hashlib
import os
import secrets
import time
from collections import defaultdict
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Body, Cookie, Depends, FastAPI, Request, Response
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from . import ai, db, service
from .schema import ENTITIES, SETTINGS
from .service import AppError

SESSION_DAYS = 14
STATIC = Path(__file__).parent / "static"
_failures = defaultdict(list)


@asynccontextmanager
async def lifespan(app):
    db.init()
    yield


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)


@app.exception_handler(AppError)
def app_error(_: Request, e: AppError):
    return JSONResponse({"ar": e.ar, "tr": e.tr}, e.status)


@app.middleware("http")
async def headers(request, call_next):
    r = await call_next(request)
    r.headers["Content-Security-Policy"] = "default-src 'self'; img-src 'self' data:; frame-ancestors 'none'"
    r.headers["X-Content-Type-Options"] = "nosniff"
    r.headers["Cache-Control"] = "no-store" if request.url.path.startswith("/api") else "no-cache"
    return r


def con():
    c = db.connect()
    try:
        yield c
    finally:
        c.close()


def _hash(token):
    return hashlib.sha256(token.encode()).hexdigest()


def me(c=Depends(con), session: str | None = Cookie(None)):
    row = session and c.execute(
        "SELECT e.* FROM sessions s JOIN employees e ON e.id=s.employee_id WHERE s.token_hash=? AND s.expires_at>? AND e.active=1",
        (_hash(session), int(time.time()))).fetchone()
    if not row:
        raise AppError("سجّل الدخول أولاً", "Önce giriş yapın", 401)
    return row


def admin(user=Depends(me)):
    if user["role"] != "admin":
        raise AppError("هذا الإجراء للمدير فقط", "Bu işlem yalnızca yönetici içindir", 403)
    return user


def entity(name: str):
    if name not in ENTITIES:
        raise AppError("القسم غير موجود", "Bölüm bulunamadı", 404)
    return name


def can_write(user, name):
    if user["role"] != "admin" and user["role"] not in ENTITIES[name]["write"]:
        raise AppError("ليس لديك صلاحية التعديل هنا", "Burada düzenleme yetkiniz yok", 403)


def _login(c, response, employee_id):
    token = secrets.token_urlsafe(32)
    c.execute("DELETE FROM sessions WHERE expires_at<?", (int(time.time()),))
    c.execute("INSERT INTO sessions VALUES(?,?,?)", (_hash(token), employee_id, int(time.time()) + SESSION_DAYS * 86400))
    response.set_cookie("session", token, max_age=SESSION_DAYS * 86400, httponly=True, samesite="strict",
                        secure=os.environ.get("HTTPS") == "1")


@app.get("/api/state")
def state(c=Depends(con), session: str | None = Cookie(None)):
    try:
        u = me(c, session)
        user = {k: u[k] for k in ("id", "name", "role")}
    except AppError:
        user = None
    return {"needs_setup": not c.execute("SELECT 1 FROM employees").fetchone(), "user": user,
            "schema": ENTITIES if user else None, "settings_schema": SETTINGS if user else None}


@app.post("/api/setup")
def setup(response: Response, data: dict = Body(), c=Depends(con)):
    with db.tx(c):
        if c.execute("SELECT 1 FROM employees").fetchone():
            raise AppError("النظام مُعدّ مسبقاً", "Sistem zaten kurulmuş", 403)
        eid = service.save(c, "employees", {**{k: data.get(k) for k in ("name", "email", "password")}, "role": "admin"}, None)
    _login(c, response, eid)
    return {"ok": True}


@app.post("/api/login")
def login(request: Request, response: Response, data: dict = Body(), c=Depends(con)):
    email = str(data.get("email") or "").strip().lower()
    key, now = (request.client.host if request.client else "", email), time.time()
    _failures[key] = [t for t in _failures[key] if now - t < 900]
    if len(_failures[key]) >= 8:
        raise AppError("محاولات كثيرة، حاول بعد 15 دقيقة", "Çok fazla deneme, 15 dakika sonra deneyin", 429)
    row = c.execute("SELECT * FROM employees WHERE email=? AND active=1", (email,)).fetchone()
    if not service.check_password(str(data.get("password") or ""), row and row["password"]):
        _failures[key].append(now)
        raise AppError("البريد أو كلمة المرور غير صحيحة", "E-posta veya parola hatalı", 401)
    _failures.pop(key, None)
    _login(c, response, row["id"])
    return {"ok": True}


@app.post("/api/logout")
def logout(response: Response, c=Depends(con), session: str | None = Cookie(None)):
    if session:
        c.execute("DELETE FROM sessions WHERE token_hash=?", (_hash(session),))
    response.delete_cookie("session")
    return {"ok": True}


@app.get("/api/overview")
def overview(c=Depends(con), user=Depends(me)):
    r = c.execute("SELECT created_at,body FROM reports ORDER BY id DESC LIMIT 1").fetchone()
    return {**service.overview(c), "report": dict(r) if r else None}


@app.get("/api/proposals")
def list_proposals(status: str | None = None, c=Depends(con), user=Depends(me)):
    return service.proposals(c, status)


@app.post("/api/proposals/{pid}/{decision}")
def decide(pid: int, decision: str, data: dict = Body({}), c=Depends(con), user=Depends(admin)):
    if decision not in ("approve", "reject"):
        raise AppError("إجراء غير معروف", "Bilinmeyen işlem", 404)
    with db.tx(c):
        return {"result_id": service.decide(c, pid, decision == "approve", user["id"], str(data.get("note") or ""))}


@app.get("/api/chat")
def get_chat(c=Depends(con), user=Depends(me)):
    return ai.transcript(c, user["id"])


@app.post("/api/chat")
def post_chat(data: dict = Body(), c=Depends(con), user=Depends(me)):
    text = str(data.get("text") or "").strip()
    if not text or len(text) > 30000:
        raise AppError("اكتب رسالة (30 ألف حرف كحد أقصى)", "Bir mesaj yazın (en fazla 30 bin karakter)")
    return ai.chat(c, user, text)


@app.post("/api/chat/new")
def new_chat(c=Depends(con), user=Depends(me)):
    ai.new_conversation(c, user["id"])
    return {"ok": True}


@app.post("/api/daily")
def run_daily(data: dict = Body({}), c=Depends(con), user=Depends(admin)):
    return {"body": ai.daily(c, "tr" if data.get("lang") == "tr" else "ar")}


@app.get("/api/settings")
def get_settings(c=Depends(con), user=Depends(admin)):
    return service.settings(c)


@app.put("/api/settings")
def put_settings(data: dict = Body(), c=Depends(con), user=Depends(admin)):
    with db.tx(c):
        service.save_settings(c, data, user["id"])
    return {"ok": True}


@app.get("/api/print/{name}/{rid}")
def print_data(name: str, rid: int, c=Depends(con), user=Depends(me)):
    return service.printable(c, name, rid)


@app.get("/api/audit")
def audit(c=Depends(con), user=Depends(admin)):
    return [dict(r) for r in c.execute(
        "SELECT a.*, e.name AS employee FROM audit a LEFT JOIN employees e ON e.id=a.employee_id ORDER BY a.id DESC LIMIT 300")]


@app.post("/api/r/quotes/{rid}/convert")
def convert(rid: int, c=Depends(con), user=Depends(me)):
    can_write(user, "orders")
    with db.tx(c):
        return {"id": service.convert_quote(c, rid, user["id"])}


@app.post("/api/r/orders/{rid}/invoice")
def invoice(rid: int, c=Depends(con), user=Depends(me)):
    can_write(user, "invoices")
    with db.tx(c):
        return {"id": service.invoice_order(c, rid, None, user["id"])}


@app.get("/api/r/{name}")
def list_records(name: str = Depends(entity), q: str = "", c=Depends(con), user=Depends(me)):
    return service.search(c, name, q)


@app.post("/api/r/{name}")
def create(name: str = Depends(entity), data: dict = Body(), c=Depends(con), user=Depends(me)):
    can_write(user, name)
    with db.tx(c):
        return {"id": service.save(c, name, data, user["id"])}


@app.put("/api/r/{name}/{rid}")
def update(rid: int, name: str = Depends(entity), data: dict = Body(), c=Depends(con), user=Depends(me)):
    can_write(user, name)
    with db.tx(c):
        return {"id": service.save(c, name, data, user["id"], rid)}


@app.delete("/api/r/{name}/{rid}")
def remove(rid: int, name: str = Depends(entity), c=Depends(con), user=Depends(admin)):
    with db.tx(c):
        service.delete(c, name, rid, user["id"])
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


app.mount("/static", StaticFiles(directory=STATIC), name="static")
