"""Try the assistant against the real Claude API on throwaway demo data:  python -m app.check

Uses a temporary database, never data/export.db. Makes a few paid API requests.
"""
import os
import sys
import tempfile

from . import ai, db, seed, service
from .schema import ENTITIES

INQUIRY = """وصلني هذا الاستفسار، جهّز اللازم:

مرحبا، أنا سامر من شركة الواحة التجريبية في عمّان، الأردن. نحتاج عرض سعر لـ 4000 كغ عدس أحمر، تسليم CIF العقبة.
هل يمكنكم الشحن خلال أسبوعين؟ وما هو رمز HS للمنتج؟"""


def records(con):
    return {e: [dict(r) for r in con.execute(f"SELECT * FROM {e}")] for e in ENTITIES}


def main():
    db.init()
    con = db.connect()
    try:
        with db.tx(con):
            seed.seed(con)
        before = records(con)
        manager = con.execute("SELECT * FROM employees WHERE id=1").fetchone()
        print("المساعد يعمل، قد يأخذ دقيقة أو أكثر...\n")
        print(ai.chat(con, manager, INQUIRY)["text"])
        made = list(reversed(service.proposals(con)))
        print("\n--- الاقتراحات ---")
        for p in made:
            print(f"#{p['id']} {p['action']} {p['entity']}: {p['reason']}\n   {p['data']}")

        quotes = [p for p in made if p["entity"] == "quotes" and p["action"] == "create"]
        checks = [
            ("لم يتغيّر أي سجل قبل الموافقة", records(con) == before),
            ("اقترح العميل الجديد", any(p["entity"] == "customers" and p["action"] == "create" for p in made)),
            ("عرض السعر: 4000 كغ بسعر القائمة = 4400", any(p.get("total") == 4400 for p in quotes)),
            ("جهّز رداً للعميل", any(p["entity"] == "messages" for p in made)),
        ]
        try:
            for p in made:
                with db.tx(con):
                    service.decide(con, p["id"], True, manager["id"])
            checks.append(("كل الاقتراحات تُنفَّذ بعد الموافقة بالترتيب", bool(made)))
        except service.AppError as e:
            checks.append((f"تنفيذ الاقتراح #{p['id']}: {e.ar}", False))
        print("\n--- النتيجة ---")
        for name, ok in checks:
            print("نجح" if ok else "فشل", "-", name)
        return all(ok for _, ok in checks)
    finally:
        con.close()


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # Windows consoles default to a code page without Arabic
    sys.stderr.reconfigure(encoding="utf-8")
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        os.environ["EXPORT_DB"] = os.path.join(folder, "check.db")
        try:
            ok = main()
        except service.AppError as e:
            sys.exit(e.ar)
    sys.exit(0 if ok else 1)
