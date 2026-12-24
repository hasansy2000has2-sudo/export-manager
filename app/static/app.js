const T = {
  app: ["إدارة التصدير", "İhracat Yönetimi"], home: ["الرئيسية", "Ana sayfa"], assistant: ["المساعد الذكي", "Yapay zekâ asistanı"],
  approvals: ["الموافقات", "Onaylar"], audit: ["سجل العمليات", "İşlem kaydı"], logout: ["خروج", "Çıkış"],
  login: ["تسجيل الدخول", "Giriş yap"], email: ["البريد", "E-posta"], password: ["كلمة المرور", "Parola"],
  setup: ["إنشاء حساب المدير", "Yönetici hesabı oluştur"], setupHint: ["أول تشغيل للنظام: أنشئ حساب المدير.", "İlk kurulum: yönetici hesabını oluşturun."],
  name: ["الاسم", "Ad soyad"], add: ["إضافة", "Ekle"], save: ["حفظ", "Kaydet"], cancel: ["إلغاء", "Vazgeç"], close: ["إغلاق", "Kapat"], del: ["حذف", "Sil"],
  search: ["بحث", "Ara"], empty: ["لا يوجد سجلات", "Kayıt yok"], number: ["الرقم", "No"], total: ["الإجمالي", "Toplam"], balance: ["المتبقي", "Kalan"], paid: ["المدفوع", "Ödenen"],
  customers: ["العملاء", "Müşteri"], open_orders: ["طلبات مفتوحة", "Açık sipariş"], active_shipments: ["شحنات جارية", "Süren sevkiyat"], pending_proposals: ["بانتظار الموافقة", "Onay bekleyen"],
  owed: ["مبالغ مستحقة لنا", "Alacaklarımız"], overdue_invoices: ["فواتير متأخرة", "Vadesi geçen faturalar"], late_shipments: ["شحنات متأخرة", "Geciken sevkiyatlar"],
  missing_docs: ["شحنات بمستندات ناقصة", "Belgesi eksik sevkiyatlar"], overdue_tasks: ["مهام متأخرة", "Geciken görevler"], none: ["لا شيء", "Yok"],
  daily: ["المراجعة اليومية", "Günlük inceleme"], runDaily: ["شغّل المراجعة الآن", "İncelemeyi başlat"], noDaily: ["لم تُجرَ مراجعة بعد. يراجع المساعد وضع الشركة ويحضّر المتابعات لموافقتك.", "Henüz inceleme yok. Asistan durumu inceler ve takipleri onayınıza hazırlar."],
  working: ["المساعد يعمل...", "Asistan çalışıyor..."], send: ["إرسال", "Gönder"], newChat: ["محادثة جديدة", "Yeni sohbet"],
  chatHint: ["اسأل عن أي شيء في النظام، أو الصق استفسار عميل ليحضّر المساعد العميل والعرض والرد. لا يُنفّذ أي تغيير قبل موافقة المدير.", "Sistemle ilgili her şeyi sorun ya da bir müşteri talebini yapıştırın; asistan müşteri kaydını, teklifi ve yanıtı hazırlar. Yönetici onaylamadan hiçbir değişiklik yapılmaz."],
  placeholder: ["اكتب رسالتك", "Mesajınızı yazın"], seeApprovals: ["عرض الاقتراحات", "Önerileri gör"],
  approve: ["موافقة وتنفيذ", "Onayla ve uygula"], reject: ["رفض", "Reddet"], noPending: ["لا يوجد اقتراحات بانتظار الموافقة", "Onay bekleyen öneri yok"], history: ["تم البت فيها", "Sonuçlananlar"],
  adminOnly: ["الموافقة للمدير فقط", "Yalnızca yönetici onaylayabilir"], approved: ["تمت الموافقة", "Onaylandı"], rejected: ["مرفوض", "Reddedildi"], done: ["تم", "Tamam"],
  create: ["إضافة", "Yeni kayıt"], update: ["تعديل", "Güncelleme"], delete: ["حذف", "Silme"], convert_quote: ["تحويل عرض سعر إلى طلب", "Teklifi siparişe çevirme"], invoice_order: ["إصدار مسودة فاتورة للطلب", "Sipariş için fatura taslağı"],
  convert: ["حوّله إلى طلب", "Siparişe çevir"], makeInvoice: ["أنشئ فاتورة", "Fatura oluştur"],
  product: ["منتج", "Ürün"], desc: ["الوصف", "Açıklama"], qty: ["الكمية", "Miktar"], price: ["سعر الوحدة", "Birim fiyat"], addItem: ["إضافة بند", "Kalem ekle"], removeItem: ["حذف البند", "Kalemi sil"],
  sureDelete: ["حذف هذا السجل نهائياً؟", "Bu kayıt kalıcı olarak silinsin mi?"], yes: ["نعم", "Evet"], no: ["لا", "Hayır"], ai: ["عبر المساعد", "asistan aracılığıyla"],
  fromProposal: ["من الاقتراح", "Öneriden"],
  net: ["تعذّر الاتصال بالخادم", "Sunucuya bağlanılamadı"], keepPw: ["اتركها فارغة للإبقاء على الحالية", "Değiştirmemek için boş bırakın"], copy: ["نسخ النص", "Metni kopyala"], reason: ["سبب الرفض (اختياري)", "Ret nedeni (isteğe bağlı)"],
};
let lang = localStorage.lang === "tr" ? "tr" : "ar", user, schema, chatBusy = false;
const t = k => T[k][lang === "ar" ? 0 : 1];
const opt = pair => pair[lang === "ar" ? 0 : 1];
const $ = s => document.querySelector(s);
const dialog = $("#dialog");

function h(tag, props = {}, ...kids) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) {
    if (v === undefined || v === null || v === false) continue;
    if (k.startsWith("on")) e.addEventListener(k.slice(2), v);
    else if (k in e && k !== "list") e[k] = v; else e.setAttribute(k, v);
  }
  e.append(...kids.flat().filter(x => x !== null && x !== undefined && x !== false));
  return e;
}
let toastTimer;
function toast(msg) {
  const box = $("#toast"); box.textContent = msg; box.classList.add("on");
  if (dialog.open) dialog.append(box); else document.body.append(box);
  clearTimeout(toastTimer); toastTimer = setTimeout(() => box.classList.remove("on"), 4500);
}
async function api(path, method = "GET", body) {
  let r;
  try { r = await fetch("/api/" + path, { method, headers: { "Content-Type": "application/json" }, body: body && JSON.stringify(body) }); }
  catch { throw new Error(t("net")); }
  const data = await r.json().catch(() => ({}));
  if (!r.ok) { if (r.status === 401 && user) { user = null; start(); } throw new Error(data[lang] || `${t("net")} (${r.status})`); }
  return data;
}
// Wraps a click: disables the button while it runs and shows errors.
const act = fn => async ev => {
  ev.preventDefault?.();
  const b = ev.submitter || ev.currentTarget; b.disabled = true;
  try { await fn(ev); } catch (e) { toast(e.message); } finally { b.disabled = false; }
};
const money = (v, cur) => h("bdi", { className: "num" }, new Intl.NumberFormat(lang === "tr" ? "tr-TR" : "en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 }).format(v) + (cur ? " " + cur : ""));
const canWrite = e => user.role === "admin" || schema[e].write.includes(user.role);
const title = (e, r) => r.number || r[schema[e].title];

function show(spec, v, r, name) {
  if (v === null || v === undefined || v === "") return "";
  if (spec.type === "money") return money(v, r.currency);
  if (spec.type === "bool") return t(v ? "yes" : "no");
  if (spec.type === "enum") return h("span", { className: "tag" }, spec.options[v] ? opt(spec.options[v]) : v);
  if (spec.type === "ref") return h("bdi", {}, String(v).startsWith("@P") ? `${t("fromProposal")} #${v.slice(2)}` : r.labels?.[name] ?? r.labels?.[`${name}:${v}`] ?? String(v));
  if (spec.type === "items") return h("div", {}, v.map(i => h("div", {}, h("bdi", {}, i.description || `${t("fromProposal")} #${String(i.product_id).slice(2)}`), ` : ${i.qty} × `, money(i.unit_price))));
  return h("bdi", {}, String(v));
}

// ---------- pages ----------
async function home(main) {
  const o = await api("overview");
  const group = (key, e, line) => h("section", { className: "card" }, h("h2", {}, t(key)),
    o[key].length ? o[key].map(r => h("button", { className: "line", onclick: act(() => edit(e, r)) }, ...line(r))) : h("span", { className: "mute" }, t("none")));
  main.append(
    h("div", { className: "head" }, h("h1", {}, t("home"))),
    h("div", { className: "stats" },
      Object.entries(o.counts).map(([k, v]) => h("div", { className: "card" }, h("b", {}, String(v)), h("span", {}, t(k)))),
      Object.entries(o.owed).map(([c, v]) => h("div", { className: "card" }, h("b", {}, money(v)), h("span", {}, `${t("owed")} (${c})`)))),
    h("section", { className: "card" }, h("h2", {}, t("daily")),
      o.report ? [h("div", { className: "mute" }, h("bdi", {}, o.report.created_at + " UTC")), h("div", { className: "pre" }, o.report.body)] : h("div", { className: "mute" }, t("noDaily")),
      user.role === "admin" && h("div", { className: "actions" }, h("button", { onclick: act(async () => { toast(t("working")); await api("daily", "POST", { lang }); render(); }) }, t("runDaily")))),
    h("div", { className: "two" },
      group("overdue_invoices", "invoices", r => [h("span", {}, h("bdi", {}, r.number), " · ", h("bdi", {}, r.labels.customer_id)), h("span", { className: "bad" }, money(r.balance, r.currency))]),
      group("late_shipments", "shipments", r => [h("span", {}, h("bdi", {}, r.number), " · ", h("bdi", {}, r.port_to || "")), h("bdi", { className: "bad" }, r.eta)]),
      group("missing_docs", "shipments", r => [h("bdi", {}, r.number), h("bdi", {}, r.etd)]),
      group("overdue_tasks", "tasks", r => [h("bdi", {}, r.title), h("bdi", { className: "bad" }, r.due_date)])));
}

async function records(main, e) {
  const ent = schema[e], cols = Object.entries(ent.fields).filter(([, s]) => s.list), box = h("div", { className: "card table" });
  let seq = 0;
  const load = async q => {
    const mine = ++seq, rows = await api(`r/${e}?q=${encodeURIComponent(q)}`);
    if (mine !== seq) return;
    if (!rows.length) return box.replaceChildren(h("div", { className: "empty" }, t("empty")));
    const extra = rows[0].total !== undefined ? ["total"] : e === "invoices" ? ["balance"] : [];
    box.replaceChildren(h("table", {},
      h("thead", {}, h("tr", {}, ent.prefix && h("th", {}, t("number")), cols.map(([, s]) => h("th", {}, s[lang])), extra.map(x => h("th", {}, t(x))))),
      h("tbody", {}, rows.map(r => h("tr", { className: "go", tabIndex: 0, onclick: () => edit(e, r).catch(x => toast(x.message)), onkeydown: ev => ev.key === "Enter" && edit(e, r).catch(x => toast(x.message)) },
        ent.prefix && h("td", {}, h("bdi", {}, r.number)), cols.map(([k, s]) => h("td", {}, show(s, r[k], r, k))), extra.map(x => h("td", {}, money(r[x], r.currency))))))));
  };
  let timer;
  main.append(h("div", { className: "head" }, h("h1", {}, ent[lang]),
    h("input", { type: "search", placeholder: t("search"), ariaLabel: t("search"), oninput: ev => { clearTimeout(timer); timer = setTimeout(() => load(ev.target.value).catch(x => toast(x.message)), 250); } }),
    canWrite(e) && h("button", { className: "main", onclick: act(() => edit(e)) }, t("add"))), box);
  await load("");
}

async function edit(e, r) {
  const ent = schema[e], writable = canWrite(e), inputs = {}, refs = {};
  const needed = new Set(Object.values(ent.fields).filter(s => s.type === "ref").map(s => s.ref));
  if (ent.fields.items) needed.add("products");
  await Promise.all([...needed].map(async n => refs[n] = await api("r/" + n)));
  const options = (n, v) => [h("option", { value: "" }, ""), ...refs[n].map(x => h("option", { value: x.id, selected: x.id === v }, n === "products" && lang === "tr" && x.name_tr || title(n, x)))];
  const field = ([k, s]) => {
    const v = r ? r[k] : s.default; let el, cls = "";
    if (s.type === "enum") el = h("select", {}, Object.entries(s.options).map(([o, l]) => h("option", { value: o, selected: o === v }, opt(l))));
    else if (s.type === "ref") el = h("select", {}, options(s.ref, v));
    else if (s.type === "bool") { el = h("input", { type: "checkbox", checked: !!v }); cls = "check"; }
    else if (s.type === "long") { el = h("textarea", { value: v || "" }); cls = "wide"; }
    else if (s.type === "money") el = h("input", { type: "number", step: "0.01", min: "0", value: v ?? "" });
    else if (s.type === "items") return items(k, s, v || []);
    else el = h("input", { type: s.type === "date" ? "date" : s.type === "password" ? "password" : "text", value: v || "", autocomplete: "new-password", placeholder: s.type === "password" && r ? t("keepPw") : "" });
    if (s.type !== "bool" && s.type !== "ref" || s.required) el.required = !!s.required;
    el.disabled = !writable;
    inputs[k] = () => s.type === "bool" ? el.checked : el.value;
    const cap = s[lang] + (s.required ? " *" : "");
    return h("label", { className: cls }, cls === "check" ? [el, cap] : [cap, el]);
  };
  const items = (k, s, list) => {
    const box = h("div", {});
    const row = (i = {}) => {
      const p = h("select", { ariaLabel: t("product"), disabled: !writable }, options("products", i.product_id));
      const d = h("input", { placeholder: t("desc"), ariaLabel: t("desc"), value: i.description || "", disabled: !writable });
      const q = h("input", { type: "number", step: "any", min: "0", placeholder: t("qty"), ariaLabel: t("qty"), value: i.qty ?? "", required: true, disabled: !writable });
      const u = h("input", { type: "number", step: "0.01", min: "0", placeholder: t("price"), ariaLabel: t("price"), value: i.unit_price ?? "", required: true, disabled: !writable });
      p.onchange = () => { const x = refs.products.find(x => x.id == p.value); if (x) { d.value = lang === "tr" && x.name_tr || x.name_ar; u.value = x.price; } };
      const line = h("div", { className: "item" }, p, d, q, u, writable && h("button", { type: "button", ariaLabel: t("removeItem"), title: t("removeItem"), onclick: () => line.remove() }, "×"));
      line.read = () => ({ product_id: p.value ? +p.value : null, description: d.value, qty: q.value, unit_price: u.value });
      return line;
    };
    box.append(...(list.length ? list : [undefined]).map(i => row(i)));
    inputs[k] = () => [...box.children].map(x => x.read());
    return h("div", { className: "wide" }, h("h2", {}, s[lang] + " *"),
      h("div", { className: "item cap" }, ["product", "desc", "qty", "price"].map(x => h("span", {}, t(x))), h("span", {})), box, writable && h("button", { type: "button", onclick: () => box.append(row()) }, t("addItem")));
  };
  const go = async (path, target) => { await api(path, "POST"); dialog.close(); toast(t("done")); location.hash = target; render(); };
  const form = h("form", { onsubmit: act(async () => {
    const data = Object.fromEntries(Object.entries(inputs).map(([k, get]) => [k, get()]));
    await api(r ? `r/${e}/${r.id}` : `r/${e}`, r ? "PUT" : "POST", data);
    dialog.close(); toast(t("done")); render();
  }) },
    h("div", { className: "head" }, h("h1", {}, r ? h("bdi", {}, title(e, r)) : `${t("add")}: ${ent[lang]}`),
      r?.total !== undefined && h("span", {}, t("total") + ": ", money(r.total, r.currency)),
      r?.balance !== undefined && h("span", {}, `${t("paid")}: `, money(r.paid), ` · ${t("balance")}: `, money(r.balance, r.currency))),
    h("div", { className: "form" }, Object.entries(ent.fields).map(field)),
    h("div", { className: "actions" },
      writable && h("button", { className: "main" }, t("save")),
      r && e === "quotes" && canWrite("orders") && h("button", { type: "button", onclick: act(() => go(`r/quotes/${r.id}/convert`, "orders")) }, t("convert")),
      r && e === "orders" && canWrite("invoices") && h("button", { type: "button", onclick: act(() => go(`r/orders/${r.id}/invoice`, "invoices")) }, t("makeInvoice")),
      r && e === "messages" && h("button", { type: "button", onclick: act(async () => { await navigator.clipboard.writeText(r.body); toast(t("done")); }) }, t("copy")),
      h("button", { type: "button", onclick: () => dialog.close() }, t(writable ? "cancel" : "close")),
      r && user.role === "admin" && h("button", { type: "button", className: "danger", onclick: act(async () => {
        if (!confirm(t("sureDelete"))) return;
        await api(`r/${e}/${r.id}`, "DELETE"); dialog.close(); render();
      }) }, t("del"))));
  dialog.replaceChildren(form); dialog.showModal();
}

function proposalCard(p) {
  const ent = schema[p.entity], pending = p.status === "pending";
  const fields = p.action === "invoice_order" ? { ...ent.fields, ...schema.invoices.fields } : ent.fields;
  const shown = p.action === "create" || p.action === "update" ? p.data : { ...p.before, ...p.data };
  const row = (k, ...v) => h("div", {}, h("span", { className: "k" }, k), h("span", { className: "v" }, ...v));
  const ctx = { labels: p.labels, currency: p.data.currency || p.before.currency };
  const note = h("input", { placeholder: t("reason"), ariaLabel: t("reason") });
  const decide = d => act(async () => { await api(`proposals/${p.id}/${d}`, "POST", { note: note.value }); toast(t("done")); render(); });
  return h("article", { className: "card" },
    h("h2", {}, `#${p.id} · ${t(p.action)}${p.action === "create" || p.action === "update" ? " · " + ent[lang] : ""} `, p.record_label && h("bdi", {}, p.record_label)),
    h("div", {}, h("bdi", {}, p.reason)),
    h("div", { className: "diff" },
      Object.entries(shown).map(([k, v]) => row(fields[k]?.[lang] || k,
        p.action === "update" && p.before[k] !== null && p.before[k] !== "" ? [h("del", {}, show(fields[k], p.before[k], ctx, k)), " ← "] : [], show(fields[k], v, ctx, k))),
      p.total !== undefined && row(t("total"), money(p.total, ctx.currency))),
    h("div", { className: "mute" }, p.requested_by_name && h("bdi", {}, p.requested_by_name + " · "), h("bdi", {}, p.created_at + " UTC"),
      !pending && ` · ${t(p.status)}`, p.decision_note && [" · ", h("bdi", {}, p.decision_note)]),
    pending && (user.role === "admin"
      ? h("div", { className: "actions" }, h("button", { className: "main", onclick: decide("approve") }, t("approve")), h("button", { className: "danger", onclick: decide("reject") }, t("reject")), h("div", { style: "" }, note))
      : h("div", { className: "mute" }, t("adminOnly"))));
}
async function approvals(main) {
  const all = await api("proposals"), pending = all.filter(p => p.status === "pending").reverse(), old = all.filter(p => p.status !== "pending");
  main.append(h("div", { className: "head" }, h("h1", {}, t("approvals"))),
    ...(pending.length ? pending.map(proposalCard) : [h("div", { className: "card empty" }, t("noPending"))]),
    ...(old.length ? [h("details", {}, h("summary", {}, `${t("history")} (${old.length})`), old.map(proposalCard))] : []));
}

async function assistant(main) {
  const log = h("div", { className: "log", ariaLive: "polite" }), input = h("textarea", { placeholder: t("placeholder"), ariaLabel: t("placeholder") });
  const bubble = m => h("div", { className: "msg " + m.role, dir: "auto" }, m.text, m.proposals?.length ? h("button", { onclick: () => location.hash = "approvals" }, `${t("seeApprovals")} (${m.proposals.length})`) : null);
  const push = el => { log.append(el); log.scrollTop = log.scrollHeight; return el; };
  const send = act(async () => {
    const text = input.value.trim(); if (!text || chatBusy) return;
    chatBusy = true; input.value = "";
    if (log.firstChild?.dataset?.hint) log.replaceChildren();
    const mine = push(bubble({ role: "user", text })), wait = push(h("div", { className: "msg mute" }, t("working")));
    try { push(bubble(await api("chat", "POST", { text }))); badge(); }
    catch (e) { mine.remove(); input.value = text; throw e; }
    finally { chatBusy = false; wait.remove(); log.scrollTop = log.scrollHeight; }
  });
  const past = await api("chat");
  main.append(h("div", { className: "chat" },
    h("div", { className: "head" }, h("h1", {}, t("assistant")), h("button", { onclick: act(async () => { await api("chat/new", "POST"); render(); }) }, t("newChat"))),
    log, h("form", { className: "compose", onsubmit: send }, input, h("button", { className: "main" }, t("send")))));
  if (past.length) past.forEach(m => push(bubble(m)));
  else { const hint = push(h("div", { className: "msg" }, t("chatHint"))); hint.dataset.hint = "1"; }
}

async function audit(main) {
  const rows = await api("audit");
  main.append(h("div", { className: "head" }, h("h1", {}, t("audit"))), h("div", { className: "card table" }, h("table", {}, h("tbody", {}, rows.map(a => {
    const text = JSON.stringify(JSON.parse(a.changes));
    return h("tr", {}, h("td", {}, h("bdi", {}, a.at)), h("td", {}, h("bdi", {}, a.employee || ""), a.proposal_id && ` (${t("ai")} #${a.proposal_id})`),
      h("td", {}, `${t(a.action)} · ${schema[a.entity][lang]} #${a.record_id}`), h("td", { title: text }, h("bdi", { className: "mute" }, text.length > 90 ? text.slice(0, 90) + "…" : text)));
  })))));
}

// ---------- shell ----------
async function badge() {
  const n = (await api("proposals?status=pending")).length, b = $("#badge");
  if (b) { b.textContent = n; b.hidden = !n; }
}
const langButton = () => h("button", { onclick: () => { lang = lang === "ar" ? "tr" : "ar"; localStorage.lang = lang; start(); } }, lang === "ar" ? "Türkçe" : "العربية");
let renderSeq = 0;
async function render() {
  if (!user) return;
  const mine = ++renderSeq, page = location.hash.slice(1) || "home", main = h("main", {});
  const link = (id, label, extra) => h("a", { href: "#" + id, "aria-current": id === page ? "page" : null }, label, extra);
  try {
    if (page === "assistant") await assistant(main); else if (page === "approvals") await approvals(main);
    else if (page === "audit" && user.role === "admin") await audit(main); else if (schema[page]) await records(main, page); else await home(main);
  } catch (e) { if (!user) return; main.replaceChildren(h("div", { className: "card bad" }, e.message)); }
  if (mine !== renderSeq) return;
  $("#app").replaceChildren(h("div", { className: "shell" }, h("nav", {}, h("strong", {}, t("app")),
    link("home", t("home")), link("assistant", t("assistant")), link("approvals", t("approvals"), h("span", { className: "badge", id: "badge", hidden: true })), h("hr"),
    Object.entries(schema).map(([k, s]) => link(k, s[lang])), user.role === "admin" && link("audit", t("audit")),
    h("div", { className: "who" }, h("span", {}, h("bdi", {}, user.name), " · ", opt(schema.employees.fields.role.options[user.role])), langButton(),
      h("button", { onclick: act(async () => { await api("logout", "POST"); user = null; start(); }) }, t("logout")))), main));
  const log = $(".log"); if (log) log.scrollTop = log.scrollHeight;
  badge().catch(() => {});
}
async function start() {
  document.documentElement.lang = lang; document.documentElement.dir = lang === "ar" ? "rtl" : "ltr"; document.title = t("app");
  let s;
  try { s = await api("state"); } catch (e) { return $("#app").replaceChildren(h("div", { className: "login" }, e.message)); }
  ({ user, schema } = s);
  if (user) return render();
  const f = (name, type, ac) => h("label", {}, t(name), h("input", { name, type, required: true, autocomplete: ac, minLength: s.needs_setup && type === "password" ? 8 : 0 }));
  $("#app").replaceChildren(h("div", { className: "login" }, h("div", { className: "card" }, h("h1", {}, t("app")), h("p", { className: "mute" }, s.needs_setup ? t("setupHint") : ""),
    h("form", { onsubmit: act(async ev => { await api(s.needs_setup ? "setup" : "login", "POST", Object.fromEntries(new FormData(ev.target))); await start(); }) },
      s.needs_setup && f("name", "text", "name"), f("email", "text", "username"), f("password", "password", s.needs_setup ? "new-password" : "current-password"),
      h("button", { className: "main" }, t(s.needs_setup ? "setup" : "login")))), langButton()));
}
addEventListener("hashchange", render);
start();
