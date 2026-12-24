"""Business rules. Every write, by a person or an approved AI proposal, goes through here."""
import hashlib
import hmac
import json
import re
import secrets
import sqlite3
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from .schema import ENTITIES, SETTINGS

ACTIONS = ("create", "update", "convert_quote", "invoice_order")
PENDING_REF = re.compile(r"^@P(\d+)$")


class AppError(Exception):
    def __init__(self, ar, tr, status=400):
        super().__init__(ar)
        self.ar, self.tr, self.status = ar, tr, status


def hash_password(pw):
    salt = secrets.token_bytes(16)
    return salt.hex() + "$" + hashlib.scrypt(pw.encode(), salt=salt, n=2**14, r=8, p=1).hex()


def check_password(pw, stored):
    if not stored:
        return False
    salt, digest = stored.split("$")
    got = hashlib.scrypt(pw.encode(), salt=bytes.fromhex(salt), n=2**14, r=8, p=1).hex()
    return hmac.compare_digest(got, digest)


# ---------- validation ----------

def _bad(spec, ar, tr):
    return AppError(f"{spec['ar']}: {ar}", f"{spec['tr']}: {tr}")


def _number(v, spec):
    try:
        if isinstance(v, bool):
            raise InvalidOperation
        d = Decimal(str(v))
        if not d.is_finite() or abs(d) > 10**12:
            raise InvalidOperation
        return d
    except InvalidOperation:
        raise _bad(spec, "رقم غير صالح", "geçersiz sayı")


def to_cents(v, spec):
    d = _number(v, spec)
    if d < 0:
        raise _bad(spec, "لا يمكن أن يكون سالباً", "negatif olamaz")
    return int((d * 100).quantize(Decimal(1), ROUND_HALF_UP))


def items_total(items):
    return sum(int((Decimal(str(i["qty"])) * to_cents(i["unit_price"], {"ar": "", "tr": ""}))
                   .quantize(Decimal(1), ROUND_HALF_UP)) for i in items)


def _ref(con, v, spec, allow_pending):
    m = PENDING_REF.match(v) if isinstance(v, str) else None
    if m and allow_pending:
        p = con.execute("SELECT * FROM proposals WHERE id=?", (m[1],)).fetchone()
        target = {"convert_quote": "orders", "invoice_order": "invoices"}.get(p["action"], p["entity"]) if p else None
        if not p or target != spec["ref"] or p["action"] == "update" or p["status"] == "rejected":
            raise _bad(spec, f"الاقتراح {v} غير صالح هنا", f"{v} önerisi burada geçerli değil")
        return v
    try:
        rid = int(v)
    except (TypeError, ValueError):
        raise _bad(spec, "مرجع غير صالح", "geçersiz kayıt")
    if not con.execute(f"SELECT 1 FROM {spec['ref']} WHERE id=?", (rid,)).fetchone():
        raise _bad(spec, f"السجل {rid} غير موجود", f"{rid} numaralı kayıt yok")
    return rid


def _clean(con, spec, v, allow_pending):
    t = spec["type"]
    if t == "bool":
        if not isinstance(v, (bool, int)):
            raise _bad(spec, "قيمة غير صالحة", "geçersiz değer")
        return int(bool(v))
    if v is None or v == "" or v == []:
        return None
    if t == "money":
        cents = to_cents(v, spec)
        if spec.get("positive") and cents == 0:
            raise _bad(spec, "يجب أن يكون أكبر من صفر", "sıfırdan büyük olmalı")
        return cents
    if t == "ref":
        return _ref(con, v, spec, allow_pending)
    if t == "enum":
        if v not in spec["options"]:
            raise _bad(spec, f"قيمة غير معروفة ({v})", f"bilinmeyen değer ({v})")
        return v
    if t == "date":
        try:
            return date.fromisoformat(v).isoformat()
        except (TypeError, ValueError):
            raise _bad(spec, "التاريخ يجب أن يكون YYYY-MM-DD", "tarih YYYY-AA-GG olmalı")
    if t == "items":
        if not isinstance(v, list):
            raise _bad(spec, "قائمة غير صالحة", "geçersiz liste")
        out = []
        for i in v:
            if not isinstance(i, dict):
                raise _bad(spec, "بند غير صالح", "geçersiz kalem")
            qty = _number(i.get("qty"), spec)
            if qty <= 0:
                raise _bad(spec, "الكمية يجب أن تكون أكبر من صفر", "miktar sıfırdan büyük olmalı")
            pid = i.get("product_id")
            pid = _ref(con, pid, {**spec, "ref": "products"}, allow_pending) if pid not in (None, "") else None
            desc = str(i.get("description") or "").strip()
            if not desc and isinstance(pid, int):
                desc = con.execute("SELECT name_ar FROM products WHERE id=?", (pid,)).fetchone()[0]
            if not desc and not pid:
                raise _bad(spec, "كل بند يحتاج منتجاً أو وصفاً", "her kalemde ürün veya açıklama olmalı")
            out.append({"product_id": pid, "description": desc, "qty": float(qty),
                        "unit_price": to_cents(i.get("unit_price"), spec) / 100})
        return json.dumps(out, ensure_ascii=False)
    if not isinstance(v, (str, int, float)):
        raise _bad(spec, "نص غير صالح", "geçersiz metin")
    v = str(v).strip()
    if len(v) > 20000:
        raise _bad(spec, "النص طويل جداً", "metin çok uzun")
    if t == "password":
        if len(v) < 8:
            raise _bad(spec, "8 أحرف على الأقل", "en az 8 karakter")
        return v
    return v or None


def clean(con, entity, data, creating, allow_pending=False):
    fields = ENTITIES[entity]["fields"]
    unknown = set(data) - set(fields)
    if unknown:
        raise AppError(f"حقول غير معروفة: {', '.join(sorted(unknown))}", f"Bilinmeyen alanlar: {', '.join(sorted(unknown))}")
    out = {}
    for name, spec in fields.items():
        if name in data:
            out[name] = _clean(con, spec, data[name], allow_pending)
        elif creating:
            d = spec.get("default")
            out[name] = int(d) if isinstance(d, bool) else d
        else:
            continue
        if out[name] is None and spec.get("required"):
            raise _bad(spec, "حقل مطلوب", "zorunlu alan")
        if out[name] is None and spec["type"] == "enum":
            out[name] = spec["default"]
    if entity == "employees" and out.get("email"):
        out["email"] = out["email"].lower()
    return out


def _paid(con, invoice_id, except_payment=None):
    return con.execute("SELECT COALESCE(SUM(amount),0) FROM payments WHERE invoice_id=? AND id IS NOT ?",
                       (invoice_id, except_payment)).fetchone()[0]


def _rules(con, entity, rid, row):
    """Rules that span records. `row` is the full row as it will be stored."""
    if entity == "payments":
        inv = con.execute("SELECT * FROM invoices WHERE id=?", (row["invoice_id"],)).fetchone()
        if inv["status"] != "issued":
            raise AppError("لا يمكن تسجيل دفعة إلا على فاتورة صادرة", "Ödeme yalnızca kesilmiş faturaya kaydedilebilir")
        left = inv["amount"] - _paid(con, inv["id"], rid)
        if row["amount"] > left:
            raise AppError(f"الدفعة أكبر من المتبقي ({left / 100:.2f})", f"Ödeme kalan tutardan büyük ({left / 100:.2f})")
    if entity == "invoices":
        if row["order_id"]:
            order = con.execute("SELECT * FROM orders WHERE id=?", (row["order_id"],)).fetchone()
            if order["customer_id"] != row["customer_id"]:
                raise AppError("الطلب يخص عميلاً آخر", "Sipariş başka bir müşteriye ait")
        if rid:
            paid = _paid(con, rid)
            old = con.execute("SELECT * FROM invoices WHERE id=?", (rid,)).fetchone()
            if paid and (row["status"] != "issued" or row["amount"] < paid or row["currency"] != old["currency"]):
                raise AppError("على الفاتورة دفعات: لا يمكن إلغاؤها أو تغيير عملتها أو إنزال مبلغها تحت المدفوع",
                               "Faturada ödeme var: iptal edilemez, para birimi değişemez, tutarı ödenenin altına inemez")
    if entity == "orders" and row["quote_id"]:
        q = con.execute("SELECT customer_id FROM quotes WHERE id=?", (row["quote_id"],)).fetchone()
        if q["customer_id"] != row["customer_id"]:
            raise AppError("عرض السعر يخص عميلاً آخر", "Teklif başka bir müşteriye ait")
    if entity == "employees" and not con.execute(
            "SELECT 1 FROM employees WHERE role='admin' AND active=1 AND id IS NOT ?", (rid,)).fetchone():
        if row["role"] != "admin" or not row["active"]:
            raise AppError("يجب أن يبقى مدير واحد مفعّل على الأقل", "En az bir aktif yönetici kalmalı")


# ---------- reading ----------

def number(entity, rid):
    return f"{ENTITIES[entity]['prefix']}-{rid:04d}"


def label(con, entity, rid):
    ent = ENTITIES[entity]
    if "prefix" in ent:
        return number(entity, rid)
    r = con.execute(f"SELECT {ent['title']} FROM {entity} WHERE id=?", (rid,)).fetchone()
    return r[0] if r else str(rid)


def view(con, entity, row):
    ent, out, labels = ENTITIES[entity], {"id": row["id"]}, {}
    if "prefix" in ent:
        out["number"] = number(entity, row["id"])
    for name, spec in ent["fields"].items():
        v = row[name]
        if spec["type"] == "password":
            continue
        if spec["type"] == "money" and v is not None:
            v = v / 100
        elif spec["type"] == "bool":
            v = bool(v)
        elif spec["type"] == "items":
            v = json.loads(v or "[]")
        elif spec["type"] == "ref" and v:
            labels[name] = label(con, spec["ref"], v)
        out[name] = v
    if "items" in out:
        out["total"] = items_total(out["items"]) / 100
    if entity == "invoices":
        paid = _paid(con, row["id"])
        out["paid"], out["balance"] = paid / 100, (row["amount"] - paid) / 100
    out["created_at"], out["labels"] = row["created_at"], labels
    return out


def raw(con, entity, rid):
    r = con.execute(f"SELECT * FROM {entity} WHERE id=?", (rid,)).fetchone()
    if not r:
        raise AppError("السجل غير موجود", "Kayıt bulunamadı", 404)
    return r


def get(con, entity, rid):
    return view(con, entity, raw(con, entity, rid))


def search(con, entity, query="", filters=None, limit=None):
    fields = ENTITIES[entity]["fields"]
    where, args = [], []
    for k, v in (filters or {}).items():
        if k not in fields or fields[k]["type"] not in ("ref", "enum", "bool", "date"):
            raise AppError(f"لا يمكن التصفية حسب {k}", f"{k} alanına göre filtrelenemez")
        where.append(f"{k} IS ?")
        args.append(v)
    rows = con.execute(f"SELECT * FROM {entity} {'WHERE ' + ' AND '.join(where) if where else ''} ORDER BY id DESC", args)
    q, out = query.strip().casefold(), []
    for r in rows:
        v = view(con, entity, r)
        if not q or q in json.dumps([v.get("number"), *[v[k] for k in fields if k in v], *v["labels"].values()],
                                    ensure_ascii=False).casefold():
            out.append(v)
            if limit and len(out) >= limit:
                break
    return out


# ---------- writing (call inside db.tx) ----------

def _audit(con, actor, proposal_id, action, entity, rid, changes):
    changes = {k: ("***" if k == "password" else v) for k, v in changes.items()}
    con.execute("INSERT INTO audit(employee_id,proposal_id,action,entity,record_id,changes) VALUES(?,?,?,?,?,?)",
                (actor, proposal_id, action, entity, rid, json.dumps(changes, ensure_ascii=False)))


def save(con, entity, data, actor, rid=None, proposal_id=None):
    vals = clean(con, entity, data, creating=rid is None)
    if entity == "employees":
        if rid is None and not vals.get("password"):
            raise AppError("كلمة المرور مطلوبة لحساب جديد", "Yeni hesap için parola gerekli")
        if vals.get("password"):
            vals["password"] = hash_password(vals["password"])
        else:
            vals.pop("password", None)
    old = dict(raw(con, entity, rid)) if rid else {}
    _rules(con, entity, rid, {**old, **vals})
    changed = {k: v for k, v in vals.items() if rid is None or old[k] != v}
    if not changed:
        return rid
    try:
        if rid is None:
            rid = con.execute(f"INSERT INTO {entity}({','.join(vals)}) VALUES({','.join('?' * len(vals))})",
                              list(vals.values())).lastrowid
            action = "create"
        else:
            con.execute(f"UPDATE {entity} SET {','.join(k + '=?' for k in changed)} WHERE id=?", [*changed.values(), rid])
            action = "update"
    except sqlite3.IntegrityError:
        raise AppError("هذه القيمة مستخدمة في سجل آخر", "Bu değer başka bir kayıtta kullanılıyor", 409)
    if entity == "employees" and ("password" in changed or changed.get("active") == 0):
        con.execute("DELETE FROM sessions WHERE employee_id=?", (rid,))
    _audit(con, actor, proposal_id, action, entity, rid, changed)
    return rid


def delete(con, entity, rid, actor):
    row = view(con, entity, raw(con, entity, rid))
    for other, ent in ENTITIES.items():
        for name, spec in ent["fields"].items():
            used = False
            if spec["type"] == "ref" and spec["ref"] == entity:
                used = con.execute(f"SELECT 1 FROM {other} WHERE {name}=?", (rid,)).fetchone()
            elif spec["type"] == "items" and entity == "products":
                used = con.execute(f"SELECT 1 FROM {other}, json_each({other}.items) j "
                                   "WHERE json_extract(j.value,'$.product_id')=?", (rid,)).fetchone()
            if used:
                raise AppError(f"لا يمكن الحذف: السجل مستخدم في {ent['ar']}", f"Silinemez: kayıt {ent['tr']} içinde kullanılıyor", 409)
    if entity == "employees":
        _rules(con, entity, rid, {"role": None, "active": 0})
    con.execute(f"DELETE FROM {entity} WHERE id=?", (rid,))
    _audit(con, actor, None, "delete", entity, rid, row)


def convert_quote(con, rid, actor, proposal_id=None):
    q = get(con, "quotes", rid)
    if q["status"] == "rejected":
        raise AppError("عرض السعر مرفوض", "Teklif reddedilmiş")
    if con.execute("SELECT 1 FROM orders WHERE quote_id=?", (rid,)).fetchone():
        raise AppError("تم تحويل هذا العرض لطلب من قبل", "Bu teklif zaten siparişe dönüştürülmüş", 409)
    save(con, "quotes", {"status": "accepted"}, actor, rid, proposal_id)
    return save(con, "orders", {"quote_id": rid, **{k: q[k] for k in
                ("customer_id", "employee_id", "currency", "incoterm", "items", "notes")}}, actor, None, proposal_id)


def invoice_order(con, rid, due_date, actor, proposal_id=None):
    o = get(con, "orders", rid)
    if o["status"] == "cancelled":
        raise AppError("الطلب ملغى", "Sipariş iptal edilmiş")
    if con.execute("SELECT 1 FROM invoices WHERE order_id=? AND status!='cancelled'", (rid,)).fetchone():
        raise AppError("يوجد فاتورة لهذا الطلب", "Bu siparişin faturası var", 409)
    return save(con, "invoices", {
        "customer_id": o["customer_id"], "order_id": rid, "amount": o["total"], "currency": o["currency"],
        "issue_date": date.today().isoformat(),
        "due_date": due_date or (date.today() + timedelta(days=30)).isoformat()}, actor, None, proposal_id)


# ---------- company settings and printing ----------

LOGO = re.compile(r"data:image/(png|jpeg);base64,[A-Za-z0-9+/]+={0,2}")


def settings(con):
    saved = {r["key"]: r["value"] for r in con.execute("SELECT * FROM settings")}
    return {k: saved.get(k, "") for k in (*SETTINGS, "logo")}


def save_settings(con, data, actor):
    old, changed = settings(con), {}
    for k, v in data.items():
        if k == "logo":
            v = v or ""
            if v and (not isinstance(v, str) or len(v) > 700_000 or not LOGO.fullmatch(v)):
                raise AppError("الشعار يجب أن يكون صورة PNG أو JPG بحجم أقل من 500 كيلوبايت",
                               "Logo 500 KB'tan küçük bir PNG veya JPG olmalı")
        elif k in SETTINGS:
            v = _clean(con, SETTINGS[k], v, False) or ""
        else:
            raise AppError(f"حقل غير معروف: {k}", f"Bilinmeyen alan: {k}")
        if v != old[k]:
            changed[k] = v
            con.execute("INSERT INTO settings VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (k, v))
    if changed:
        _audit(con, actor, None, "update", "settings", None, {k: "..." if k == "logo" else v for k, v in changed.items()})


def printable(con, entity, rid):
    """Everything a printed quote or invoice shows. Internal notes are left out on purpose."""
    if entity not in ("quotes", "invoices"):
        raise AppError("لا يمكن طباعة هذا القسم", "Bu bölüm yazdırılamaz", 404)
    doc = get(con, entity, rid)
    order = get(con, "orders", doc["order_id"]) if doc.get("order_id") else None
    source = doc if entity == "quotes" else order
    # An invoice may differ from its order (a deposit, say). Then the order's lines would not
    # add up to the invoice, so none are returned and the page prints a single line instead.
    if entity == "invoices" and order and (order["total"], order["currency"]) != (doc["amount"], doc["currency"]):
        source = None
    items = []
    for i in source["items"] if source else []:
        p = get(con, "products", i["product_id"]) if i["product_id"] else {}
        own_text = i["description"] not in (p.get("name_ar"), p.get("name_tr"))
        items.append({"ar": i["description"] if own_text else p["name_ar"],
                      "tr": i["description"] if own_text else p["name_tr"] or p["name_ar"],
                      "hs_code": p.get("hs_code"), "origin": p.get("origin"), "unit": p.get("unit"),
                      "qty": i["qty"], "unit_price": i["unit_price"], "total": items_total([i]) / 100})
    customer = get(con, "customers", doc["customer_id"])
    company = get(con, "companies", customer["company_id"]) if customer["company_id"] else None
    pick = lambda r, keys: {k: r.get(k) for k in keys} if r else None
    return {
        "number": doc["number"], "status": doc["status"], "currency": doc["currency"], "items": items,
        "date": doc.get("issue_date") or doc["created_at"][:10],
        "valid_until": doc.get("valid_until"), "due_date": doc.get("due_date"),
        "incoterm": (doc if entity == "quotes" else order or {}).get("incoterm"),
        "order": order["number"] if order else None,
        "total": doc["total"] if entity == "quotes" else doc["amount"],
        "paid": doc.get("paid", 0), "balance": doc.get("balance"),
        "customer": pick(customer, ("name", "language", "phone", "email")),
        "company": pick(company, ("name", "country", "city", "tax_no", "phone", "email")),
        "seller": settings(con),
    }


# ---------- AI proposals ----------

def propose(con, requested_by, action, entity, record_id, data, reason):
    """Queue a change. Nothing in the business tables is touched until an admin approves."""
    if action not in ACTIONS or entity not in ENTITIES:
        raise AppError("إجراء غير معروف", "Bilinmeyen işlem")
    if ENTITIES[entity].get("ai_write") is False:
        raise AppError("الذكاء الاصطناعي لا يعدّل حسابات الموظفين", "Yapay zekâ çalışan hesaplarını değiştiremez")
    if not str(reason or "").strip():
        raise AppError("السبب مطلوب", "Gerekçe gerekli")
    data, before = data or {}, {}
    if action == "create":
        record_id = None
        clean(con, entity, data, True, allow_pending=True)
    else:
        if action == "convert_quote" and entity != "quotes" or action == "invoice_order" and entity != "orders":
            raise AppError("الإجراء لا يناسب هذا القسم", "İşlem bu bölüme uygun değil")
        current = get(con, entity, record_id)
        if action == "update":
            if not data:
                raise AppError("لا يوجد تغييرات", "Değişiklik yok")
            clean(con, entity, data, False, allow_pending=True)
            before = {k: current[k] for k in data}
        else:
            # The approver sees these amounts, so approval must fail if they change meanwhile.
            before = {k: current[k] for k in ("customer_id", "currency", "items", "status")}
            allowed = {"due_date"} if action == "invoice_order" else set()
            if set(data) - allowed:
                raise AppError("حقول غير مسموحة لهذا الإجراء", "Bu işlem için izin verilmeyen alanlar")
            if data:
                clean(con, "invoices", data, False)
    return con.execute(
        "INSERT INTO proposals(requested_by,action,entity,record_id,data,before,reason) VALUES(?,?,?,?,?,?,?)",
        (requested_by, action, entity, record_id, json.dumps(data, ensure_ascii=False),
         json.dumps(before, ensure_ascii=False), str(reason).strip())).lastrowid


def _resolve(con, v):
    if isinstance(v, list):
        return [_resolve(con, x) for x in v]
    if isinstance(v, dict):
        return {k: _resolve(con, x) for k, x in v.items()}
    m = PENDING_REF.match(v) if isinstance(v, str) else None
    if not m:
        return v
    p = con.execute("SELECT * FROM proposals WHERE id=?", (m[1],)).fetchone()
    if not p or p["status"] != "approved":
        raise AppError(f"وافق على الاقتراح رقم {m[1]} أولاً", f"Önce {m[1]} numaralı öneriyi onaylayın", 409)
    return p["result_id"]


def decide(con, pid, approve, admin_id, note=""):
    p = con.execute("SELECT * FROM proposals WHERE id=?", (pid,)).fetchone()
    if not p:
        raise AppError("الاقتراح غير موجود", "Öneri bulunamadı", 404)
    if p["status"] != "pending":
        raise AppError("تم البت في هذا الاقتراح", "Bu öneri zaten sonuçlandırılmış", 409)
    result = None
    if approve:
        entity, rid = p["entity"], p["record_id"]
        data = {k: _resolve(con, v) if ENTITIES[entity]["fields"].get(k, {}).get("type") in ("ref", "items") else v
                for k, v in json.loads(p["data"]).items()}
        if rid:
            current = get(con, entity, rid)
            if any(current.get(k) != v for k, v in json.loads(p["before"]).items()):
                raise AppError("تغيّر السجل بعد إعداد الاقتراح. ارفضه واطلب اقتراحاً جديداً",
                               "Kayıt öneriden sonra değişti. Reddedip yeni öneri isteyin", 409)
        if p["action"] == "convert_quote":
            result = convert_quote(con, rid, admin_id, pid)
        elif p["action"] == "invoice_order":
            result = invoice_order(con, rid, data.get("due_date"), admin_id, pid)
        else:
            result = save(con, entity, data, admin_id, rid, pid)
    con.execute("UPDATE proposals SET status=?,decided_by=?,decided_at=datetime('now'),decision_note=?,result_id=? WHERE id=?",
                ("approved" if approve else "rejected", admin_id, (note or "").strip() or None, result, pid))
    return result


def proposals(con, status=None, limit=200):
    out = []
    for r in con.execute(f"SELECT * FROM proposals {'WHERE status=?' if status else ''} ORDER BY id DESC LIMIT ?",
                         ([status] if status else []) + [limit]):
        p = {**dict(r), "data": json.loads(r["data"]), "before": json.loads(r["before"]), "labels": {}}
        fields = ENTITIES[p["entity"]]["fields"]
        for side in ("data", "before"):
            for k, v in p[side].items():
                if fields.get(k, {}).get("type") == "ref" and isinstance(v, int):
                    p["labels"][f"{k}:{v}"] = label(con, fields[k]["ref"], v)
        if p["record_id"]:
            p["record_label"] = label(con, p["entity"], p["record_id"])
        p["requested_by_name"] = label(con, "employees", p["requested_by"]) if p["requested_by"] else None
        items = p["data"].get("items") or (p["before"].get("items") if p["action"] != "update" else None)
        if items:
            for i in items:
                if not i.get("description") and isinstance(i.get("product_id"), int):
                    i["description"] = label(con, "products", i["product_id"])
            p["total"] = items_total(items) / 100
        out.append(p)
    return out


# ---------- overview ----------

def overview(con, today=None):
    today = today or date.today().isoformat()
    soon = (date.fromisoformat(today) + timedelta(days=7)).isoformat()
    invoices = [i for i in search(con, "invoices", filters={"status": "issued"}) if i["balance"] > 0]
    owed = {}
    for i in invoices:
        owed[i["currency"]] = round(owed.get(i["currency"], 0) + i["balance"], 2)
    ships = [s for s in search(con, "shipments") if s["status"] not in ("delivered", "cancelled")]
    docs = ("doc_invoice", "doc_packing", "doc_origin", "doc_bl")
    return {
        "today": today,
        "counts": {
            "customers": con.execute("SELECT COUNT(*) FROM customers").fetchone()[0],
            "open_orders": con.execute("SELECT COUNT(*) FROM orders WHERE status NOT IN ('completed','cancelled')").fetchone()[0],
            "active_shipments": len(ships),
            "pending_proposals": con.execute("SELECT COUNT(*) FROM proposals WHERE status='pending'").fetchone()[0],
        },
        "owed": owed,
        "overdue_invoices": [i for i in invoices if i["due_date"] < today],
        "late_shipments": [s for s in ships if s["eta"] and s["eta"] < today],
        "missing_docs": [s for s in ships if s["etd"] and s["etd"] <= soon and not all(s[d] for d in docs)],
        "overdue_tasks": [t for t in search(con, "tasks", filters={"status": "open"}) if t["due_date"] and t["due_date"] < today],
    }
