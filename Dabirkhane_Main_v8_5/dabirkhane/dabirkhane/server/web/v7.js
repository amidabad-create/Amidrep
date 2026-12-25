/* نسخه ۷٫۵ — تکمیل‌های وب روی موتور ۷٫۴:
   ۱) ماه حقوق با نام ماه و عنوان «فیش حقوقی شهریور ۱۴۰۵» (سمت سرور)
   ۲) مقادیر سالانه جدید (روز کاری، تعداد پایه عیدی)، سرفصل‌های بودجه، ضرایب پیش‌بینی بودجه
   ۳) حذف شده‌ها (سطل بازیافت) در تنظیمات وب
   ۴) پیام‌های سیستمی بالای صفحه، مفاصاحساب اهالی، بازبینی سریع وضعیت اقتصادی خانوارها
   ۵) گزارش ماهانه بخشداری و پیش‌بینی بودجه سال آتی در گزارش‌ها
   ۶) اقساط عوارض پرونده در پنل پروانه وب
   همه‌ی امکانات ۷٫۳ و ۷٫۴ (نمودارهای جمع‌شدنی، خروجی Word پروانه با کروکی، قالب فیش HTML، ...) حفظ شده است. */

/* ---------- نرخ‌های حقوق: هم‌تراز با موتور نسخه ۷٫۵ (کلیدهای جدید) ---------- */
var V6PAY = {days_in_month: 30, daily_hours: 7.33, overtime_factor: 1.4, overtime_base_hours: 220, overtime_max_hours: 120,
             ins_employee_pct: 7, ins_employer_pct: 23, max_children: 2, hardship_pct: 10, train_factor: 1.176,
             train_max_hours: 50, tax_exempt: 0, late_factor: 1, absence_extra_factor: 0};
var V6PAYL = {days_in_month: 'روز مبنای ماه', daily_hours: 'ساعت کار روزانه', overtime_factor: 'ضریب اضافه‌کاری',
              overtime_base_hours: 'مخرج فرمول اضافه‌کاری (مزد ÷ این عدد)', overtime_max_hours: 'سقف ساعت اضافه‌کاری در ماه',
              ins_employee_pct: 'بیمه سهم کارمند (درصد)', ins_employer_pct: 'بیمه سهم کارفرما (درصد)',
              max_children: 'سقف فرزند مشمول', hardship_pct: 'سختی کار آتش‌نشان (درصد مجموع حقوق پایه و بن)',
              train_factor: 'ضریب پاداش آموزش', train_max_hours: 'سقف ساعت آموزش در سال',
              tax_exempt: 'معافیت ماهانه مالیات (ریال)', late_factor: 'ضریب جریمه تأخیر',
              absence_extra_factor: 'ضریب کسر اضافه غیبت غیرموجه (هر روز)'};

/* ---------- پروانه: خروجی از سرور (هم‌تراز با دسکتاپ؛ کروکی و مختصات گوشه‌های ملک) ---------- */
pExp = function (only) {
  only = only ? String(only) : '';
  pCap(); syncPermitEngineers(); save();
  if (!pcur.tids.length) { alert('حداقل یک فرم انتخاب کنید.'); return; }
  if (only && pcur.tids.map(String).indexOf(only) < 0) return;
  var mis = (only ? (function () { var t0 = pk(only); return t0 ? (only[0] == 't' ? tvars(t0) : (t0.vars || [])).filter(function (v) { return !hid(v) && HID0.indexOf(v) < 0; }) : []; })() : pList()).filter(function (v) { return REQ.indexOf(v) > -1 && String(pcur.vals[v] || '').trim() === ''; });
  if (mis.length && !confirm('این مشخصات ضروری هنوز وارد نشده است:\n' + mis.join('، ') + '\n\nبا این حال خروجی گرفته شود؟')) return;
  save().then(function () {
    return v6api('permit/out', {id: pcur.id, only: only});
  }).then(function (j) {
    if (!j || !j.ok) return v6err(j);
    postDocx(j.fname, j.spec.docs);
  });
};

/* ---------- پیام‌های سیستمی (بالای صفحه) ---------- */
function v6SysToggle() {
  var b = $('sysmsgs'); if (!b) return;
  var open = b.style.display === 'none';
  b.style.display = open ? '' : 'none';
  var a = $('sysarrow'); if (a) a.textContent = open ? '▾' : '▸';
  if (open) v6SysRefresh(true);
}
function v6SysRefresh(quiet) {
  fetch('/api/v6/dash').then(function (r) { return r.json(); }).then(function (d) {
    var bar = $('sysbar'); if (!bar) return;
    var al = (d.alerts || []);
    if (!ME || ME.role === 'council') { bar.style.display = 'none'; return; }
    bar.style.display = '';
    var c = $('syscnt'); if (c) c.textContent = al.length ? '(' + fa(al.length) + ' پیام)' : '(پیام جدیدی نیست)';
    var box = $('sysmsgs'); if (!box) return;
    box.innerHTML = al.length ? al.slice(0, 10).map(function (a, i) {
      return '<div class="v6-al ' + a.level + '" style="cursor:pointer" onclick="v6Alert(' + i + ')">' + (a.level === 'danger' ? '⛔ ' : a.level === 'warn' ? '⚠ ' : 'ℹ ') + esc(a.text) + '</div>';
    }).join('') : '<div class="hint">پیام جدیدی نیست؛ همه‌چیز مرتب است.</div>';
    V6.alerts = al;
  }).catch(function () {});
}
setInterval(function () { v6SysRefresh(true); }, 60000);
setTimeout(function () { v6SysRefresh(true); }, 800);

/* ---------- تنظیمات: درجه دهیاری، مقادیر سالانه حقوق، سرفصل بودجه، ضرایب پیش‌بینی، حذف شده‌ها ---------- */
/* نسخه ۷٫۶: «تعداد روز کاری» از تنظیمات حذف شد — روزهای کارکرد از تقویم شمسی می‌آید و روی فیش قابل تغییر است */
var V6PAYL2 = {min_daily: 'حداقل مزد روزانه (ریال)',
               housing: 'حق مسکن (ریال)', bon: 'بن / اقلام مصرفی خانوار (ریال)', taahol: 'حق تأهل (ریال؛ مجرد و متأهل)',
               seniority_daily: 'پایه سنوات روزانه (ریال)', eid_bases: 'تعداد پایه‌ی عیدی (۱ تا ۳؛ هر پایه = حداقل مزد ماهانه)'};
var V6PAY_ANNUAL = {min_daily: 0, housing: 0, bon: 0, taahol: 0, seniority_daily: 0, eid_bases: 2};

var _v6SetExtras0 = v6SetExtras;
v6SetExtras = function () {
  _v6SetExtras0();
  var c = db.cfg, yr = c.payroll_year || {}, y = Object.keys(yr).filter(function (k) { return en(String(k)) === en(today().slice(0, 4)); })[0] || today().slice(0, 4);
  var p = Object.assign({}, V6PAY_ANNUAL, yr[y] || {});
  var h = '<div class="card"><b>درجه دهیاری</b><p class="hint">درجه دهیاری مبنای فوق‌العاده شغل و مزایای سرپرستی دهیار است (درجه ۱و۲: ٪۱۰، ۳و۴: ٪۱۵، ۵و۶: ٪۲۰ از مجموع حقوق پایه و بن).</p>' +
    '<select id="v6grade" style="max-width:220px">' + [1, 2, 3, 4, 5, 6].map(function (g) { return '<option value="' + g + '"' + (String(c.grade) === String(g) ? ' selected' : '') + '>درجه ' + fa(g) + '</option>'; }).join('') + '</select>' +
    '<button class="b" onclick="v6GradeSave()">ذخیره درجه</button></div>';
  h += '<div class="card"><b>مقادیر سالانه حقوق (مشترک برای همه پرسنل)</b><p class="hint">حداقل مزد ماهانه و حق اولاد (۳ × حداقل مزد روزانه هر فرزند) خودکار محاسبه می‌شوند و ورود دستی ندارند. پایه سنوات همیشه دو شکل پرداخت می‌شود: ماهانه (روزانه × روزهای کارکرد) + یک پایه سالانه با حقوق بهمن.</p>' +
    '<div class="row"><div><label>سال</label><input id="v6payY" value="' + fa(y) + '"></div></div><div class="dg">' +
    Object.keys(V6PAYL2).map(function (k) { return '<div><label>' + V6PAYL2[k] + '</label><input data-ak="' + k + '" inputmode="numeric" value="' + v6Fmt(p[k]) + '"></div>'; }).join('') + '</div>' +
    '<button class="b" onclick="v6PayYearSave()">ذخیره مقادیر سالانه</button></div>';
  h += '<div class="card"><b>قالب فیش حقوقی (HTML)</b><p class="hint">قالب فعال: ' + esc((c.fish_tpl || {}).name || 'قالب پیش‌فرض فیش حقوقی دهیاری') + '. عنوان ماه روی فیش با نام ماه درج می‌شود («فیش حقوقی شهریور ۱۴۰۵»). سطری که {{عنوان_مزایا}} یا {{عنوان_کسورات}} دارد به تعداد آیتم‌های هر شخص تکرار می‌شود.</p>' +
    '<button class="b s" onclick="$(\'v6fishf\').click()">آپلود قالب HTML</button><input type="file" id="v6fishf" class="hide" accept=".html,.htm" onchange="v6FishTpl(this)">' +
    '<button class="b s" onclick="window.open(\'/api/v6/payroll/slips-preview\',\'_blank\')">پیش‌نمایش قالب فیش</button>' +
    '<button class="b d" onclick="v6FishTplReset()">بازگشت به قالب پیش‌فرض</button></div>';
  h += '<div class="card"><b>بودجه دهیاری</b><p class="hint">از نسخه ۷٫۶ همه‌ی بخش‌های بودجه — سرفصل‌های کل و تفضیلی مطابق بخشنامه بودجه ۱۴۰۵، قوانین بخشنامه و ضرایب پیش‌بینی سال آتی — به بخش «بودجه» در گروه «مالی و عمرانی» منتقل شده است.</p>' +
    '<button class="b s" onclick="go(\'budget\')">رفتن به بخش بودجه</button></div>';
  h += '<div class="card"><b>حذف شده‌ها (سطل بازیافت)</b><p class="hint">هر اهالی، پرسنل، نامه، پروانه، سند مالی و هر آیتم دیگری که حذف می‌شود اول به اینجا منتقل می‌شود؛ «بازگرداندن» به بخش اصلی برمی‌گرداند و «حذف قطعی» برای همیشه پاک می‌کند (با پیوست‌ها).</p><div id="v6bin"></div>' +
    '<button class="b s" onclick="v6BinRefresh()">نمایش/به‌روزرسانی فهرست</button></div>';
  $('v').insertAdjacentHTML('beforeend', h);
  v6GradeInit();
  v6BinRefresh();
};
function v6GradeInit() { var g = $('v6grade'); if (g && db.cfg.grade) g.value = String(db.cfg.grade); }
function v6GradeSave() {
  pull().then(function () { db.cfg.grade = $('v6grade').value; return save(); }).then(function () { alert('درجه دهیاری ذخیره شد.'); });
}
function v6PayYearSave() {
  var y = en($('v6payY').value).trim(), bad = '';
  if (!/^\d{4}$/.test(y)) { alert('سال را به شکل ۱۴۰۵ وارد کنید.'); return; }
  var o = {};
  document.querySelectorAll('[data-ak]').forEach(function (e) { var v = parseInt(en(e.value).replace(/\D/g, ''), 10) || 0; o[e.dataset.ak] = v; });
  o.work_days = 0;   /* دیگر در تنظیمات ذخیره نمی‌شود */
  if (!o.eid_bases) o.eid_bases = 2;
  if (o.eid_bases < 1 || o.eid_bases > 3) { alert('تعداد پایه‌ی عیدی باید ۱ تا ۳ باشد.'); return; }
  o.min_wage = 0; o.child_allowance = 0; o.eid_bonus = 0; o.seniority_mode = 'both';
  pull().then(function () {
    var tbl = db.cfg.payroll_year = db.cfg.payroll_year || {};
    tbl[y] = Object.assign({}, tbl[y] || {}, o);
    return save();
  }).then(function () { alert('مقادیر سالانه حقوق ذخیره شد.'); });
}
function v6FishTpl(inp) {
  var f = inp.files[0]; if (!f) return;
  f.text().then(function (t) { return pull().then(function () { db.cfg.fish_tpl = {name: f.name, html: t}; return save(); }); })
    .then(function () { inp.value = ''; alert('قالب فیش ثبت شد و در چاپ فیش‌ها استفاده می‌شود.'); render(); });
}
function v6FishTplReset() {
  if (!confirm('قالب به پیش‌فرض بازگردد؟')) return;
  pull().then(function () { delete db.cfg.fish_tpl; return save(); }).then(function () { alert('قالب پیش‌فرض فعال شد.'); render(); });
}

/* ---------- سرفصل‌های بودجه (تنظیمات وب) ---------- */
var V6BG = [];
function v6BudgetRender() {
  var host = $('v6budget'); if (!host) return;
  function row(x, i) {
    return '<div class="v6-todo" data-i="' + i + '">' +
      '<input data-bk="code" placeholder="کد" value="' + esc(fa(x.code || '')) + '" style="max-width:90px">' +
      '<input data-bk="title" placeholder="عنوان سرفصل" value="' + esc(x.title || '') + '" style="min-width:230px">' +
      '<select data-bk="kind"><option' + (x.kind === 'درآمد' ? ' selected' : '') + '>درآمد</option><option' + (x.kind !== 'درآمد' ? ' selected' : '') + '>هزینه</option></select>' +
      '<input data-bk="amount" data-money="1" placeholder="مبلغ مصوب سال" value="' + v6Fmt(x.amount) + '" style="max-width:150px">' +
      '<button class="b d" onclick="this.parentNode.remove()">حذف</button></div>';
  }
  host.innerHTML = V6BG.map(row).join('') || '<div class="hint">سرفصلی ثبت نشده است.</div>';
  host.querySelectorAll('[data-money]').forEach(function (e) { e.addEventListener('input', function () { v6Money(e); }); });
}
function v6BudgetLoad() {
  return fetch('/api/v6/budget').then(function (r) { return r.json(); }).then(function (j) { V6BG = j.items || []; if ($('v6budget')) v6BudgetRender(); });
}
function v6BudgetAdd() {
  V6BG.push({id: '', code: '', title: '', kind: 'هزینه', amount: 0, note: ''});
  v6BudgetRender();
}
function v6BudgetSave() {
  var items = [];
  document.querySelectorAll('#v6budget .v6-todo').forEach(function (r) {
    var g = function (k) { var e = r.querySelector('[data-bk="' + k + '"]'); return e ? (e.tagName === 'SELECT' ? e.value : en(e.value).replace(/\D/g, '') || e.value) : ''; };
    var title = r.querySelector('[data-bk="title"]');
    if (!title || !title.value.trim()) return;
    items.push({id: V6BG[+r.dataset.i] ? V6BG[+r.dataset.i].id : '', code: g('code'), title: title.value.trim(),
                kind: g('kind') === 'درآمد' ? 'درآمد' : 'هزینه', amount: en((r.querySelector('[data-bk="amount"]') || {}).value || '').replace(/\D/g, '') || 0, note: ''});
  });
  v6api('budget/save', {items: items}).then(function (j) {
    if (!j.ok) return v6err(j);
    alert(fa(items.length) + ' سرفصل ذخیره شد.');
    pull().then(function () { V6.meta = null; });
  });
}
function v6ForecastLoad() {
  fetch('/api/v6/budget').then(function (r) { return r.json(); }).then(function (j) {
    var fc = j.forecast_cfg || {};
    var e = $('v6fcp'); if (e) e.value = fa(fc.personnel_pct || 30);
    e = $('v6fcc'); if (e) e.value = fa(fc.current_pct || 20);
    e = $('v6fci'); if (e) e.value = fa(fc.income_pct || 10);
  });
}
function v6ForecastSave() {
  var fc = {personnel_pct: en($('v6fcp').value).replace(/\D/g, '') || 30, current_pct: en($('v6fcc').value).replace(/\D/g, '') || 20, income_pct: en($('v6fci').value).replace(/\D/g, '') || 10};
  v6api('budget/save', {items: V6BG, forecast: fc}).then(function (j) { if (!j.ok) return v6err(j); alert('ضرایب پیش‌بینی بودجه ذخیره شد.'); });
}

/* ---------- حذف شده‌ها (سطل بازیافت) ---------- */
function v6BinRefresh() {
  fetch('/api/v6/recycle').then(function (r) { return r.json(); }).then(function (j) {
    var host = $('v6bin'); if (!host) return;
    var rows = j.rows || [];
    host.innerHTML = rows.length ? '<div class="v6-scroll" style="max-height:260px;overflow:auto"><table class="v6-tbl"><tr><th>نام بخش</th><th>عنوان مورد</th><th>تاریخ حذف</th><th>حذف‌کننده</th><th></th></tr>' +
      rows.map(function (b) {
        return '<tr><td>' + esc(b.label || '') + '</td><td>' + esc(b.title || '') + '</td><td>' + fa(b.date || '') + '</td><td>' + esc(b.by || '') + '</td>' +
          '<td><button class="b s" onclick="v6BinRestore(\'' + b.id + '\')">بازگرداندن</button><button class="b d" onclick="v6BinPurge(\'' + b.id + '\')">حذف قطعی</button></td></tr>';
      }).join('') + '</table></div>' : '<div class="hint">سطل بازیافت خالی است.</div>';
  });
}
function v6BinRestore(id) { v6api('recycle/restore', {id: id}).then(function (j) { if (!j.ok) return v6err(j); alert('به بخش اصلی بازگردانده شد.'); pull().then(function () { V6.meta = null; v6BinRefresh(); }); }); }
function v6BinPurge(id) { if (!confirm('این مورد برای همیشه حذف شود؟ (با پیوست‌ها؛ قابل بازگشت نیست)')) return; v6api('recycle/purge', {id: id}).then(function (j) { if (!j.ok) return v6err(j); alert('حذف قطعی انجام شد.'); v6BinRefresh(); }); }

/* ---------- گزارش‌ها: گزارش ماهانه بخشداری + پیش‌بینی بودجه سال آتی ---------- */
var _v6Reports0 = v6Reports;
v6Reports = function () {
  _v6Reports0();
  var row = document.querySelector('#v .card .row');
  if (row && !$('v6rchY')) {
    var d = document.createElement('div');
    d.innerHTML = '<label>سال (نمودارهای ماهانه)</label><input id="v6rchY" value="' + fa(today().slice(0, 4)) + '" onchange="v6RepYear()">';
    row.appendChild(d);
  }
  if (!$('v6rep75')) {
    document.body.insertAdjacentHTML('beforeend', '');
    var host = $('v') ;
    if (host) host.insertAdjacentHTML('afterbegin', '<div class="card" id="v6rep75"><b>گزارش‌های ترکیبی</b>' +
      '<div class="row"><div><label>سال (گزارش ماهانه / پیش‌بینی بودجه)</label><input id="v6r75y" value="' + fa(today().slice(0, 4)) + '" style="max-width:110px"></div>' +
      '<div><label>ماه (گزارش ماهانه)</label><select id="v6r75m">' + ['فروردین', 'اردیبهشت', 'خرداد', 'تیر', 'مرداد', 'شهریور', 'مهر', 'آبان', 'آذر', 'دی', 'بهمن', 'اسفند'].map(function (m, i) { return '<option value="' + (i + 1) + '"' + (i + 1 === (parseInt(today().slice(5, 7), 10) || 1) ? ' selected' : '') + '>' + m + '</option>'; }).join('') + '</select></div></div>' +
      '<button class="b" onclick="v6MonthlyReport()">گزارش ماهانه بخشداری (چاپ)</button>' +
      '<button class="b s" onclick="v6Forecast75()">پیش‌بینی بودجه سال آتی</button>' +
      '<button class="b s" onclick="v6ForecastXlsx()">Excel پیش‌بینی بودجه</button>' +
      '<p class="hint">گزارش ماهانه شامل اقدامات روزانه، پروانه‌های صادرشده، پیگیری‌ها، نامه‌ها با نمودار ارتباط با دستگاه‌ها، برنامه‌های فرهنگی، مصوبات شورا و خلاصه مالی ماه است. پیش‌بینی بودجه: پرسنل با رشد تنظیم‌شده (پیش‌فرض ٪۳۰)، جاری از اسناد امسال و برنامه‌های شورا برای سال آتی.</p></div>');
  }
};
function v6MonthlyReport() {
  var y = en($('v6r75y').value).trim() || today().slice(0, 4), m = $('v6r75m').value;
  window.open('/api/v6/report/monthly?year=' + encodeURIComponent(y) + '&month=' + encodeURIComponent(m), '_blank');
}
function v6Forecast75() {
  var y = en($('v6r75y').value).trim() || today().slice(0, 4);
  fetch('/api/v6/report/forecast?year=' + encodeURIComponent(y)).then(function (r) { return r.json(); }).then(function (j) {
    if (j.errors) return v6err(j);
    $('rpr') && ($('rpr').innerHTML = '<b>' + esc(j.title) + '</b><table class="v6-tbl"><tr>' + j.headers.map(function (h) { return '<th>' + esc(h) + '</th>'; }).join('') + '</tr>' +
      j.rows.map(function (r) { return '<tr>' + r.map(function (c) { return '<td>' + esc(c) + '</td>'; }).join('') + '</tr>'; }).join('') + '</table>' +
      j.notes.map(function (n) { return '<p class="hint">' + esc(n) + '</p>'; }).join(''));
  });
}
function v6ForecastXlsx() {
  var y = en($('v6r75y').value).trim() || today().slice(0, 4);
  window.open('/api/v6/report/forecast?year=' + encodeURIComponent(y) + '&fmt=xlsx', '_blank');
}

/* ---------- بانک اهالی (وب): مفاصاحساب + خانوارها ---------- */
var _vResidents0 = vResidents;
vResidents = function () {
  _vResidents0();
  var host = $('v');
  if (host) host.insertAdjacentHTML('afterbegin', '<div class="card"><b>مفاصاحساب و وضعیت اقتصادی خانوارها</b>' +
    '<div class="row"><div><label>ساکن (برای مفاصاحساب)</label><select id="v6mfs">' + db.H.map(function (r) { return '<option value="' + r.id + '">' + esc(rFull(r) || 'بدون نام') + '</option>'; }).join('') + '</select></div></div>' +
    '<button class="b" onclick="v6Mofasa()">صدور و چاپ مفاصاحساب</button>' +
    '<button class="b s" onclick="go(\'households\')">وضعیت اقتصادی خانوارها (بخش خانوارها)</button>' +
    '<p class="hint">مفاصاحساب وضعیت عوارض و پرونده‌های فرد را بررسی و به‌صورت چاپی با سربرگ رسمی صادر می‌کند. ثبت سابقه‌ی صدور در بخش «مفاصاحساب‌ها».</p></div>');
};
function v6Mofasa() {
  var id = $('v6mfs').value;
  if (!id) return alert('ابتدا یک ساکن انتخاب کنید (یا بانک اهالی خالی است).');
  window.open('/api/v6/mofasa?id=' + encodeURIComponent(id), '_blank');
}

/* ---------- خانوارها (وب): بازبینی سریع وضعیت اقتصادی ---------- */
function v6Households() {
  if (!V6.meta || !V6.meta.schemas.HH) { $('v').innerHTML = '<div class="card">دسترسی به این بخش مجاز نیست.</div>'; return; }
  var s = V6.meta.schemas.HH;
  var econ = ['خیلی خوب', 'خوب', 'متوسط', 'ضعیف', 'خیلی ضعیف (نیازمند حمایت)'];
  fetch('/api/v6/list?key=HH&q=').then(function (r) { return r.json(); }).then(function (j) {
    var h = '<div class="card"><b>وضعیت اقتصادی خانوارها — بازبینی و ویرایش سریع</b><p class="hint">برای هر خانوار وضعیت اقتصادی را تغییر دهید و «ذخیره تغییرها» را بزنید؛ برای ویرایش کامل، خانوار را از بخش اصلی باز کنید.</p><div class="v6-scroll" style="max-height:460px;overflow:auto"><table class="v6-tbl"><tr><th>شماره خانوار</th><th>سرپرست</th><th>اعضا</th><th>وضعیت اقتصادی</th><th>درآمد تقریبی (ریال)</th><th></th></tr>' +
      (j.rows.length ? j.rows.map(function (r, i) {
        var cells = r.cells;
        return '<tr data-id="' + r.id + '"><td>' + esc(cells[0]) + '</td><td>' + esc(cells[1]) + '</td><td>' + esc(cells[4] || '—') + '</td>' +
          '<td><select class="v6he">' + econ.map(function (e) { return '<option' + (cells[2] === e ? ' selected' : '') + '>' + e + '</option>'; }).join('') + '</select></td>' +
          '<td><input class="v6hi" data-money="1" value="' + esc(cells[3] || '') + '" style="max-width:140px"></td>' +
          '<td><button class="b s" onclick="v6HHOpen(' + r.id + ')">ویرایش کامل</button></td></tr>';
      }).join('') : '<tr><td colspan="6" class="empty">خانواری ثبت نشده است؛ با ثبت «شماره خانوار» در بانک اهالی خودکار ساخته می‌شود.</td></tr>') + '</table></div>' +
      '<button class="b" onclick="v6HHSave()">ذخیره تغییرها</button><button class="b s" onclick="v6Open(\'HH\',0)">+ خانوار جدید</button></div>';
    $('v').innerHTML = h;
    document.querySelectorAll('.v6hi').forEach(function (e) { e.addEventListener('input', function () { v6Money(e); }); });
  });
  v6SectionCharts('households');
}
function v6HHSave() {
  var jobs = [];
  document.querySelectorAll('tr[data-id]').forEach(function (tr) {
    var sel = tr.querySelector('.v6he'), inc = tr.querySelector('.v6hi');
    if (!sel) return;
    jobs.push(v6api('save', {key: 'HH', record: {id: +tr.dataset.id, econ: sel.value, income: en(inc.value).replace(/\D/g, '')}, is_new: false}));
  });
  Promise.all(jobs).then(function () { alert('وضعیت اقتصادی خانوارها ذخیره شد.'); pull().then(v6Households); });
}
function v6HHOpen(id) { v6Open('HH', id); }

/* ---------- پروانه (وب): اقساط عوارض در پنل پرونده ---------- */
var _v6PermitPanel0 = v6PermitPanel;
v6PermitPanel = function () {
  _v6PermitPanel0();
  var box = $('v6pp'); if (!box || !pcur.id) return;
  setTimeout(function () {
    var info = V6.pinfo; if (!info) return;
    var ways = ['نقدی', 'چک', 'حواله / واریز بانکی', 'کارت / پوز'];
    var host = $('v6pays');
    if (!host) {
      box.insertAdjacentHTML('beforeend', '<b style="display:block;margin-top:10px">پرداخت عوارض (اقساط)</b><div id="v6pays"></div>' +
        '<button class="b s" onclick="v6PayAdd()">+ افزودن قسط / پرداخت</button><button class="b" onclick="v6PaysSave()">ذخیره اقساط</button>' +
        '<p class="hint">نحوه پرداخت، شماره چک و شماره رسید واریزی هر قسط را ثبت کنید؛ اقساط «در انتظار پرداخت» یک روز قبل و همان روز سررسید (و هر روز تا پرداخت‌شدن) در پیام‌های سیستمی می‌آیند.</p>');
    }
    host = $('v6pays');
    var t = info.pays_totals || {};
    host.innerHTML = '<p class="hint">جمع قابل پرداخت: ' + v6Fmt(t.total) + ' · پرداخت‌شده: ' + v6Fmt(t.paid) + ' · باقی‌مانده: ' + v6Fmt(t.remaining) + '</p>' +
      (info.pays || []).map(function (p, i) { return v6PayRow(p, i); }).join('');
  }, 300);
};
function v6PayRow(p, i) {
  var ways = ['نقدی', 'چک', 'حواله / واریز بانکی', 'کارت / پوز'];
  return '<div class="v6-todo v6payrow" data-i="' + i + '">' +
    '<input data-pk="amount" data-money="1" placeholder="مبلغ (ریال)" value="' + v6Fmt(p.amount) + '" style="max-width:140px">' +
    '<input data-pk="due" placeholder="سررسید ۱۴۰۵/۰۶/۱۰" value="' + esc(fa(p.due || '')) + '" style="max-width:130px">' +
    '<select data-pk="way">' + ways.map(function (w) { return '<option' + (p.way === w ? ' selected' : '') + '>' + w + '</option>'; }).join('') + '</select>' +
    '<input data-pk="check_no" placeholder="شماره چک" value="' + esc(fa(p.check_no || '')) + '" style="max-width:120px">' +
    '<input data-pk="receipt_no" placeholder="شماره رسید واریزی" value="' + esc(fa(p.receipt_no || '')) + '" style="max-width:140px">' +
    '<select data-pk="status"><option' + (p.status !== 'پرداخت‌شده' ? ' selected' : '') + '>در انتظار پرداخت</option><option' + (p.status === 'پرداخت‌شده' ? ' selected' : '') + '>پرداخت‌شده</option></select>' +
    '<button class="b d" onclick="this.parentNode.remove()">حذف</button></div>';
}
function v6PayAdd() {
  var host = $('v6pays'); if (!host) return;
  host.insertAdjacentHTML('beforeend', v6PayRow({}, host.querySelectorAll('.v6payrow').length));
  host.querySelectorAll('[data-money]').forEach(function (e) { if (!e._m) { e._m = 1; e.addEventListener('input', function () { v6Money(e); }); } });
}
function v6PaysSave() {
  var pays = [];
  document.querySelectorAll('#v6pays .v6payrow').forEach(function (r) {
    var g = function (k) { var e = r.querySelector('[data-pk="' + k + '"]'); return e ? (e.tagName === 'SELECT' ? e.value : en(e.value)) : ''; };
    var amt = en((r.querySelector('[data-pk="amount"]') || {}).value || '').replace(/\D/g, '');
    if (!amt) return;
    pays.push({amount: amt, due: en((r.querySelector('[data-pk="due"]') || {}).value || ''), way: g('way'), check_no: en(g('check_no')),
               receipt_no: en(g('receipt_no')), status: g('status')});
  });
  v6SaveQuiet().then(function (ok) {
    if (!ok) return;
    v6api('permit/pays', {id: pcur.id, pays: pays}).then(function (j) {
      if (!j.ok) return v6err(j);
      alert(fa(pays.length) + ' قسط/پرداخت ذخیره شد.');
      pull().then(function () { v6PermitPanel(); });
    });
  });
}

/* ---------- صفحه خانوارها (روی ماژول عمومی سوار می‌شود) ---------- */
var _render0_75 = render;
render = function () {
  if (tab === 'households') return v6meta().then(function () { v6Households(); });
  return _render0_75();
};

/* ---------- گزارش‌ها: فیلد سال برای نمودارهای تحلیلی (مثل دسکتاپ) ---------- */
var _v6Reports1 = v6Reports;
// (سال نمودار همان کد ۷٫۴ حفظ شده است)
function v6RepYear() {
  var y = en($('v6rchY').value).trim() || today().slice(0, 4);
  fetch('/api/v6/charts?section=reports&year=' + encodeURIComponent(y)).then(function (r) { return r.json(); }).then(function (j) {
    V6.rcharts = j.charts || [];
    var sel = $('v6rchart');
    if (sel) { var cur = sel.value; sel.innerHTML = V6.rcharts.map(function (c, i) { return '<option value="' + i + '">' + esc(c.title) + '</option>'; }).join(''); sel.value = cur; }
    v6RepChart();
  });
}

/* ==================== نسخه ۷٫۶ — بخش بودجه (گروه مالی و عمرانی) ==================== */
function v6BudgetPage() {
  $('v').innerHTML = '<div id="v6charts"></div>' +
    '<div class="card"><b>سرفصل‌های بودجه دهیاری (کل و تفضیلی — مطابق بخشنامه بودجه ۱۴۰۵)</b>' +
    '<p class="hint">این سرفصل‌ها در «امور مالی» (انتخاب سرفصل سند)، «برنامه‌های سال آتی شورا» و «پیش‌بینی بودجه سال آتی» استفاده می‌شوند. ' +
    'ساختار پیش‌فرض از بخشنامه بودجه سال ۱۴۰۵ دهیاری‌ها گرفته شده است: درآمدها، هزینه‌های جاری (فصل ۱ تا ۴) و هزینه‌های عمرانی/سرمایه‌ای. ' +
    'بودجه دهیاری مشتمل بر دو بخش جاری و عمرانی است (حداکثر ۶۰٪ جاری و حداقل ۴۰٪ سرمایه‌ای).</p>' +
    '<div id="v6budget" class="v6-scroll" style="max-height:420px;overflow:auto"></div>' +
    '<button class="b s" onclick="v6BudgetAdd()">+ افزودن سرفصل</button>' +
    '<button class="b" onclick="v6BudgetSave()">ذخیره سرفصل‌ها</button>' +
    '<button class="b s" onclick="v6BudgetReset()">بازنشانی به ساختار بخشنامه ۱۴۰۵</button></div>' +
    '<div class="card"><b>قوانین بخشنامه بودجه سال ۱۴۰۵ + کنترل خودکار</b><p class="hint">قوانین کلیدی بخشنامه بودجه ۱۴۰۵ دهیاری‌های کشور و نتیجه‌ی کنترل خودکار بودجه‌ی فعلی شما با همان قوانین:</p>' +
    '<div id="v6brules" class="v6-scroll" style="max-height:320px;overflow:auto"></div>' +
    '<button class="b s" onclick="v6BudgetRules(true)">بررسی مجدد بودجه</button></div>' +
    '<div class="card"><b>ضرایب پیش‌بینی بودجه سال آتی</b><p class="hint">هزینه‌ی پرسنلی سال آتی = هزینه‌ی واقعی امسال (فیش‌ها + بیمه سهم کارفرما) × (۱ + رشد پرسنلی؛ مثلاً ۳۰). گزارش کامل و چاپ: «گزارش‌ها ← پیش‌بینی بودجه سال آتی».</p>' +
    '<div class="row"><div><label>رشد هزینه پرسنلی (درصد)</label><input id="v6fcp" inputmode="numeric"></div><div><label>رشد سایر هزینه‌های جاری (درصد)</label><input id="v6fcc" inputmode="numeric"></div><div><label>رشد درآمدها (درصد)</label><input id="v6fci" inputmode="numeric"></div></div>' +
    '<button class="b" onclick="v6ForecastSave()">ذخیره ضرایب</button></div>';
  v6SectionCharts('finance');
  v6BudgetLoad();
  v6ForecastLoad();
  v6BudgetRules(false);
}

function v6BudgetRules(showAlert) {
  fetch('/api/v6/budget/rules').then(function (r) { return r.json(); }).then(function (j) {
    var host = $('v6brules');
    if (host) {
      var rows = (j.rules || []).map(function (x) { return '<tr><td style="max-width:190px">' + esc(x.src || '') + '</td><td>' + esc(x.text || '') + '</td></tr>'; }).join('');
      var warns = (j.warns || []);
      var warnHtml = warns.length
        ? '<p style="color:#a03020;margin:8px 0 0"><b>نتیجه‌ی کنترل خودکار:</b><br>· ' + warns.map(function (w) { return esc(w); }).join('<br>· ') + '</p>'
        : '<p class="hint" style="margin:8px 0 0">نتیجه‌ی کنترل خودکار: مشکلی بر اساس قوانین بخشنامه دیده نشد.</p>';
      host.innerHTML = '<table class="v6-tbl"><tr><th>مستند قانون</th><th>متن قانون</th></tr>' + rows + '</table>' + warnHtml;
    }
    if (showAlert && warns && warns.length) alert('نتیجه‌ی کنترل:\n· ' + warns.join('\n· '));
  });
}

function v6BudgetReset() {
  if (!confirm('همه‌ی سرفصل‌ها با ساختار بخشنامه بودجه ۱۴۰۵ جایگزین شود؟\nسرفصل‌ها و مبالغ فعلی حفظ نمی‌شوند.')) return;
  v6api('budget/reset', {}).then(function (j) {
    if (!j.ok) return v6err(j);
    pull().then(function () { V6.meta = null; v6BudgetLoad(); alert('سرفصل‌ها به ساختار بخشنامه بودجه ۱۴۰۵ بازنشانی شد.'); });
  });
}

/* ---------- نسخه ۷٫۶: خانوارها به‌صورت سربرگ داخل «بانک اهالی و خانوارها» ---------- */
var _v6ResRender0 = null;
(function () {
  var _render0 = render;
  render = function () {
    if (tab !== 'residents') return _render0();
    return _render0().then ? _render0().then(v6ResidentsHH) : ( _render0(), v6ResidentsHH() );
  };
})();

function v6ResidentsHH() {
  /* خلاصه‌ی خانوارها زیر بانک اهالی (نسخه ۷٫۶): خانوارها سربرگ همین بخش هستند */
  fetch('/api/v6/list?key=HH&q=')
    .then(function (r) { return r.json(); })
    .then(function (j) {
      var host = document.getElementById('v');
      if (!host || !j.rows || !j.rows.length || document.getElementById('v6hhp')) return;
      var body = j.rows.slice(0, 25).map(function (r) {
        return '<tr>' + r.cells.map(function (c) { return '<td>' + esc(String(c == null || c === '' ? '—' : c)) + '</td>'; }).join('') + '</tr>';
      }).join('');
      host.insertAdjacentHTML('beforeend',
        '<div class="card" id="v6hhp"><b>خانوارها (سربرگ خانوارهای بانک اهالی)</b>' +
        '<p class="hint">خانوارها دیگر آیتم جدا در نوار کنار ندارند؛ ۲۵ مورد اول این‌جا آمده است. ویرایش و «بازبینی سریع وضعیت اقتصادی» در فهرست کامل:</p>' +
        '<table class="v6-tbl"><tr>' + j.cols.map(function (h) { return '<th>' + esc(h) + '</th>'; }).join('') + '</tr>' + body + '</table>' +
        '<button class="b s" onclick="go(\'households\')">مدیریت کامل خانوارها</button></div>');
    });
}
