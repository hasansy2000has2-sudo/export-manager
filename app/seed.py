"""Fictional demo data, only for an empty database:  python -m app.seed"""
import sys
from datetime import date, timedelta

from . import db, service


def day(n):
    return (date.today() + timedelta(days=n)).isoformat()


def seed(con):
    def add(entity, **data):
        return service.save(con, entity, data, None)

    pw = "demo1234"
    admin = add("employees", name="مدير تجريبي", email="admin@example.com", role="admin", password=pw)
    sales = add("employees", name="موظف مبيعات تجريبي", email="sales@example.com", role="sales", password=pw)
    ship = add("employees", name="موظف شحن تجريبي", email="shipping@example.com", role="shipping", password=pw)
    c1 = add("companies", name="شركة النخيل التجريبية", country="العراق", city="بغداد")
    c2 = add("companies", name="Örnek Gıda Ltd.", country="Türkiye", city="Mersin")
    k1 = add("customers", name="عميل تجريبي 1", company_id=c1, status="active", language="ar", owner_id=sales)
    k2 = add("customers", name="Örnek Müşteri 2", company_id=c2, status="active", language="tr", owner_id=sales)
    p1 = add("products", name_ar="زيت زيتون", name_tr="Zeytinyağı", sku="OIL-1", unit="kg", price="6.50", currency="USD")
    p2 = add("products", name_ar="عدس أحمر", name_tr="Kırmızı mercimek", sku="LEN-1", unit="kg", price="1.10", currency="USD")
    q1 = add("quotes", customer_id=k1, employee_id=sales, status="sent", valid_until=day(20), incoterm="CIF",
             items=[{"product_id": p1, "qty": 2000, "unit_price": "6.50"}, {"product_id": p2, "qty": 5000, "unit_price": "1.10"}])
    add("quotes", customer_id=k2, employee_id=sales, valid_until=day(10), incoterm="FOB",
        items=[{"product_id": p2, "qty": 10000, "unit_price": "1.05"}])
    o1 = service.convert_quote(con, q1, admin)
    add("shipments", order_id=o1, status="in_transit", carrier="ناقل تجريبي", container_no="DEMO0000001",
        port_from="Mersin", port_to="أم قصر", etd=day(-12), eta=day(-2), doc_invoice=True, doc_packing=True)
    inv = service.invoice_order(con, o1, day(-5), admin)
    service.save(con, "invoices", {"status": "issued"}, admin, inv)
    add("payments", invoice_id=inv, amount="5000", paid_on=day(-3), method="حوالة")
    add("tasks", title="طلب شهادة المنشأ", employee_id=ship, due_date=day(-1))


if __name__ == "__main__":
    db.init()
    c = db.connect()
    if c.execute("SELECT 1 FROM employees").fetchone():
        sys.exit("Database is not empty; nothing was added.")
    with db.tx(c):
        seed(c)
    print("admin@example.com / demo1234")
