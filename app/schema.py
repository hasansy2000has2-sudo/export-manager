"""Single definition of every section: the database, validation, UI and AI all read it."""

CURRENCIES = {"USD": ("دولار", "Dolar"), "EUR": ("يورو", "Euro"), "TRY": ("ليرة تركية", "Türk lirası")}
ROLES = {
    "admin": ("مدير", "Yönetici"),
    "sales": ("مبيعات", "Satış"),
    "shipping": ("شحن", "Sevkiyat"),
    "accounting": ("محاسبة", "Muhasebe"),
}


def f(type, ar, tr, **kw):
    return {"type": type, "ar": ar, "tr": tr, **kw}



# The company's own details, printed on quotes and invoices. The logo is handled separately.
SETTINGS = {
    "name": f("text", "اسم شركتك", "Şirketinizin adı"),
    "address": f("long", "العنوان", "Adres"),
    "phone": f("text", "الهاتف", "Telefon"),
    "email": f("text", "البريد", "E-posta"),
    "tax_no": f("text", "الرقم الضريبي", "Vergi no"),
    "bank": f("long", "بيانات البنك (تُطبع على الفواتير)", "Banka bilgileri (faturada yazdırılır)"),
    "terms_ar": f("long", "شروط عرض السعر بالعربي", "Arapça teklif şartları"),
    "terms_tr": f("long", "شروط عرض السعر بالتركي", "Türkçe teklif şartları"),
}

ENTITIES = {
    "companies": {
        "ar": "الشركات", "tr": "Şirketler", "title": "name", "write": ["sales"],
        "fields": {
            "name": f("text", "اسم الشركة", "Şirket adı", required=True, list=True),
            "country": f("text", "البلد", "Ülke", list=True),
            "city": f("text", "المدينة", "Şehir", list=True),
            "tax_no": f("text", "الرقم الضريبي", "Vergi no"),
            "phone": f("text", "الهاتف", "Telefon", list=True),
            "email": f("text", "البريد", "E-posta"),
            "notes": f("long", "ملاحظات", "Notlar"),
        },
    },
    "customers": {
        "ar": "العملاء", "tr": "Müşteriler", "title": "name", "write": ["sales"],
        "fields": {
            "name": f("text", "اسم العميل", "Müşteri adı", required=True, list=True),
            "company_id": f("ref", "الشركة", "Şirket", ref="companies", list=True),
            "status": f("enum", "الحالة", "Durum", default="lead", list=True, options={
                "lead": ("محتمل", "Aday"), "active": ("نشط", "Aktif"), "inactive": ("غير نشط", "Pasif")}),
            "language": f("enum", "لغة التواصل", "İletişim dili", default="ar", options={
                "ar": ("عربي", "Arapça"), "tr": ("تركي", "Türkçe")}),
            "phone": f("text", "الهاتف", "Telefon", list=True),
            "email": f("text", "البريد", "E-posta"),
            "owner_id": f("ref", "الموظف المسؤول", "Sorumlu çalışan", ref="employees", list=True),
            "notes": f("long", "ملاحظات", "Notlar"),
        },
    },
    "employees": {
        "ar": "الموظفون", "tr": "Çalışanlar", "title": "name", "write": [], "ai_write": False,
        "fields": {
            "name": f("text", "الاسم", "Ad soyad", required=True, list=True),
            "email": f("text", "بريد الدخول", "Giriş e-postası", required=True, list=True, unique=True),
            "role": f("enum", "الدور", "Rol", default="sales", list=True, options=ROLES),
            "phone": f("text", "الهاتف", "Telefon", list=True),
            "active": f("bool", "حساب مفعّل", "Hesap aktif", default=True, list=True),
            "password": f("password", "كلمة المرور", "Parola"),
        },
    },
    "products": {
        "ar": "المنتجات", "tr": "Ürünler", "title": "name_ar", "write": ["sales"],
        "fields": {
            "name_ar": f("text", "الاسم بالعربي", "Arapça adı", required=True, list=True),
            "name_tr": f("text", "الاسم بالتركي", "Türkçe adı", list=True),
            "sku": f("text", "رمز المنتج", "Ürün kodu", list=True),
            "hs_code": f("text", "رمز HS الجمركي", "GTİP / HS kodu", list=True),
            "origin": f("text", "بلد المنشأ", "Menşe ülke"),
            "unit": f("text", "الوحدة", "Birim", default="kg", list=True),
            "price": f("money", "السعر", "Fiyat", required=True, list=True),
            "currency": f("enum", "العملة", "Para birimi", default="USD", list=True, options=CURRENCIES),
        },
    },
    "quotes": {
        "ar": "عروض الأسعار", "tr": "Teklifler", "prefix": "Q", "write": ["sales"],
        "fields": {
            "customer_id": f("ref", "العميل", "Müşteri", ref="customers", required=True, list=True),
            "employee_id": f("ref", "الموظف", "Çalışan", ref="employees"),
            "status": f("enum", "الحالة", "Durum", default="draft", list=True, options={
                "draft": ("مسودة", "Taslak"), "sent": ("مُرسل", "Gönderildi"),
                "accepted": ("مقبول", "Kabul edildi"), "rejected": ("مرفوض", "Reddedildi")}),
            "currency": f("enum", "العملة", "Para birimi", default="USD", list=True, options=CURRENCIES),
            "valid_until": f("date", "صالح حتى", "Geçerlilik tarihi", list=True),
            "incoterm": f("text", "شرط التسليم (FOB, CIF...)", "Teslim şekli (FOB, CIF...)"),
            "items": f("items", "البنود", "Kalemler", required=True),
            "notes": f("long", "ملاحظات", "Notlar"),
        },
    },
    "orders": {
        "ar": "الطلبات", "tr": "Siparişler", "prefix": "S", "write": ["sales"],
        "fields": {
            "customer_id": f("ref", "العميل", "Müşteri", ref="customers", required=True, list=True),
            "quote_id": f("ref", "عرض السعر", "Teklif", ref="quotes", unique=True, list=True),
            "employee_id": f("ref", "الموظف", "Çalışan", ref="employees"),
            "status": f("enum", "الحالة", "Durum", default="confirmed", list=True, options={
                "confirmed": ("مؤكد", "Onaylandı"), "preparing": ("قيد التجهيز", "Hazırlanıyor"),
                "shipped": ("تم الشحن", "Sevk edildi"), "completed": ("مكتمل", "Tamamlandı"),
                "cancelled": ("ملغى", "İptal")}),
            "currency": f("enum", "العملة", "Para birimi", default="USD", list=True, options=CURRENCIES),
            "incoterm": f("text", "شرط التسليم (FOB, CIF...)", "Teslim şekli (FOB, CIF...)"),
            "items": f("items", "البنود", "Kalemler", required=True),
            "notes": f("long", "ملاحظات", "Notlar"),
        },
    },
    "shipments": {
        "ar": "الشحنات", "tr": "Sevkiyatlar", "prefix": "SH", "write": ["shipping"],
        "fields": {
            "order_id": f("ref", "الطلب", "Sipariş", ref="orders", required=True, list=True),
            "status": f("enum", "الحالة", "Durum", default="planned", list=True, options={
                "planned": ("مخططة", "Planlandı"), "in_transit": ("في الطريق", "Yolda"),
                "customs": ("في الجمارك", "Gümrükte"), "delivered": ("تم التسليم", "Teslim edildi"),
                "cancelled": ("ملغاة", "İptal")}),
            "carrier": f("text", "شركة النقل", "Taşıyıcı", list=True),
            "container_no": f("text", "رقم الحاوية", "Konteyner no", list=True),
            "port_from": f("text", "ميناء الشحن", "Yükleme limanı"),
            "port_to": f("text", "ميناء الوصول", "Varış limanı", list=True),
            "etd": f("date", "تاريخ الشحن", "Yükleme tarihi", list=True),
            "eta": f("date", "الوصول المتوقع", "Tahmini varış", list=True),
            "doc_invoice": f("bool", "الفاتورة التجارية جاهزة", "Ticari fatura hazır", default=False),
            "doc_packing": f("bool", "قائمة التعبئة جاهزة", "Çeki listesi hazır", default=False),
            "doc_origin": f("bool", "شهادة المنشأ جاهزة", "Menşe şahadetnamesi hazır", default=False),
            "doc_bl": f("bool", "بوليصة الشحن جاهزة", "Konşimento hazır", default=False),
            "notes": f("long", "ملاحظات", "Notlar"),
        },
    },
    "invoices": {
        "ar": "الفواتير", "tr": "Faturalar", "prefix": "INV", "write": ["accounting"],
        "fields": {
            "customer_id": f("ref", "العميل", "Müşteri", ref="customers", required=True, list=True),
            "order_id": f("ref", "الطلب", "Sipariş", ref="orders", list=True),
            "status": f("enum", "الحالة", "Durum", default="draft", list=True, options={
                "draft": ("مسودة", "Taslak"), "issued": ("صادرة", "Kesildi"), "cancelled": ("ملغاة", "İptal")}),
            "amount": f("money", "المبلغ", "Tutar", required=True, positive=True, list=True),
            "currency": f("enum", "العملة", "Para birimi", default="USD", list=True, options=CURRENCIES),
            "issue_date": f("date", "تاريخ الإصدار", "Düzenleme tarihi"),
            "due_date": f("date", "تاريخ الاستحقاق", "Vade tarihi", required=True, list=True),
            "notes": f("long", "ملاحظات", "Notlar"),
        },
    },
    "payments": {
        "ar": "الدفعات", "tr": "Ödemeler", "prefix": "PAY", "write": ["accounting"],
        "fields": {
            "invoice_id": f("ref", "الفاتورة", "Fatura", ref="invoices", required=True, list=True),
            "amount": f("money", "المبلغ (بعملة الفاتورة)", "Tutar (fatura para biriminde)",
                        required=True, positive=True, list=True),
            "paid_on": f("date", "تاريخ الدفع", "Ödeme tarihi", required=True, list=True),
            "method": f("text", "طريقة الدفع", "Ödeme yöntemi", list=True),
            "notes": f("long", "ملاحظات", "Notlar"),
        },
    },
    "tasks": {
        "ar": "المهام", "tr": "Görevler", "title": "title", "write": ["sales", "shipping", "accounting"],
        "fields": {
            "title": f("text", "المهمة", "Görev", required=True, list=True),
            "employee_id": f("ref", "الموظف", "Çalışan", ref="employees", list=True),
            "due_date": f("date", "الموعد", "Son tarih", list=True),
            "status": f("enum", "الحالة", "Durum", default="open", list=True, options={
                "open": ("مفتوحة", "Açık"), "done": ("منجزة", "Tamamlandı")}),
            "notes": f("long", "تفاصيل", "Ayrıntılar"),
        },
    },
    "messages": {
        "ar": "رسائل العملاء", "tr": "Müşteri mesajları", "title": "subject", "write": ["sales", "accounting"],
        "fields": {
            "subject": f("text", "الموضوع", "Konu", required=True, list=True),
            "customer_id": f("ref", "العميل", "Müşteri", ref="customers", required=True, list=True),
            "status": f("enum", "الحالة", "Durum", default="ready", list=True, options={
                "ready": ("جاهزة للإرسال", "Gönderime hazır"), "sent": ("أُرسلت", "Gönderildi")}),
            "body": f("long", "نص الرسالة", "Mesaj metni", required=True),
        },
    },
}
