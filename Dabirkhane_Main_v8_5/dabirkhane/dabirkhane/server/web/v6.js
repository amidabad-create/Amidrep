/* نسخه ۶ — رابط وب: داشبورد، برنامه‌ها، ماژول‌های جدید، جستجوی سراسری، گزارش‌ها، تنخواه، اموال،
   نامه‌ها (یک سربرگ)، فرستنده از بانک دستگاه‌ها، هزارگان، خروجی پروانه، کروکی.
   منطق اصلی (اعتبارسنجی، شماره‌گذاری، هشدار، گزارش) روی سرور و مشترک با نسخه‌ی دسکتاپ است. */
var V6 = {meta: null, cur: null};
var V6TABS = [['dash', 'داشبورد'], ['todo', 'برنامه‌ها'], ['dailylog', 'اقدامات روزانه'], ['letters', 'نامه‌ها'], ['permit', 'پروانه ساخت'], ['properties', 'بانک املاک'], ['map', 'نقشه'],
  ['residents', 'بانک اهالی و خانوارها'], ['complaints', 'درخواست‌ها و شکایات'], ['projects', 'پروژه‌های عمرانی'], ['contracts', 'قراردادها'],
  ['finance', 'امور مالی'], ['services', 'خدمات و کارکرد ماشین‌آلات'], ['clearances', 'مفاصاحساب‌ها'], ['budget', 'بودجه'], ['council', 'شورا'], ['plans', 'برنامه‌های سال آتی'], ['resolutions', 'مصوبات و رأی‌گیری'], ['cashbox', 'تنخواه‌گردان'], ['assets', 'اموال و تأسیسات'],
  ['orgs', 'بانک دستگاه‌ها'], ['cultural', 'فرهنگی و اجتماعی'], ['referrals', 'ارجاعات'], ['personnel', 'پرسنل دهیاری'], ['payroll', 'حقوق و دستمزد'], ['crisis', 'بحران و آتش‌نشانی'], ['reports', 'گزارش‌ها'],
  ['tpl', 'نمونه‌ها'], ['set', 'تنظیمات'], ['users', 'کاربران']];
/* گروه‌بندی نوار کناری */
var V6GROUPS = [['', ['dash']], ['کارتابل', ['todo', 'dailylog', 'letters', 'referrals', 'complaints']], ['ساخت‌وساز و املاک', ['permit', 'properties', 'map', 'residents']],
  ['مالی و عمرانی', ['budget', 'projects', 'contracts', 'finance', 'services', 'clearances', 'cashbox', 'assets']], ['پرسنل', ['personnel', 'payroll']],
  ['شورا و ارتباطات', ['council', 'plans', 'resolutions', 'orgs', 'cultural']], ['ایمنی و بحران', ['crisis']], ['سامانه', ['reports', 'tpl', 'set', 'users']]];
var V6MODTAB = {todo: 'TD', crisis: 'FI', dailylog: 'DL', properties: 'PR', complaints: 'CP', projects: 'PJ', contracts: 'CT', finance: 'FN', services: 'SV', orgs: 'OR', cultural: 'CU', referrals: 'WF', personnel: 'PS', plans: 'PL', clearances: 'MF'};
TABS = V6TABS;

function v6api(path, body) {
  var o = body === undefined ? {} : {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)};
  return fetch('/api/v6/' + path, o).then(function (r) { return r.json().then(function (j) { j._st = r.status; return j; }); });
}
function v6err(j) { alert((j && j.errors ? j.errors : ['خطای ناشناخته']).join('\n')); }
function v6meta() {
  if (V6.meta) return Promise.resolve(V6.meta);
  return fetch('/api/v6/meta').then(function (r) { return r.json(); }).then(function (m) { V6.meta = m; return m; });
}
function v6ok(t) {
  if (!ME) return false;
  if (t === 'new') t = 'letters';
  if (ME.role === 'dehyar') return true;
  if (t === 'users') return false;
  if (ME.role === 'clerk' && ME.perms) return t === 'dash' || ME.perms.indexOf(t) >= 0;     // دسترسی سفارشی
  if (ME.role === 'council') return t === 'council' || t === 'resolutions';
  return ['council', 'users', 'cashbox', 'assets', 'finance', 'contracts', 'audit', 'backup', 'resolutions', 'personnel', 'payroll'].indexOf(t) < 0;
}
allowed = v6ok;
nav = function () {
  var cur = tab === 'new' ? 'letters' : tab;
  var lab = {}; V6TABS.forEach(function (t) { lab[t[0]] = t[1]; });
  $('nav').innerHTML = V6GROUPS.map(function (g) {
    var items = g[1].filter(function (k) { return v6ok(k); });
    if (!items.length) return '';
    return (g[0] ? '<div class="gh">' + g[0] + '</div>' : '') + items.map(function (k) {
      return '<button class="' + (cur === k ? 'on' : '') + '" onclick="go(\'' + k + '\')">' + lab[k] + '</button>';
    }).join('');
  }).join('') + (ME && ME.role !== 'council' ? '<button class="v6-searchbtn" onclick="v6Search()">🔍 جستجوی سراسری</button>' : '') +
    (ME ? '<button onclick="logout()">خروج (' + esc(ME.name) + ')</button>' : '');
  if (db && db.cfg) $('ttl').textContent = db.cfg.org + ' · دبیرخانه';
  var db_ = $('dashbtn'); if (db_) db_.classList.toggle('hide', !(ME && v6ok('dash')));     // دکمه‌ی سریع داشبورد در همه‌ی صفحه‌ها
  var hu = $('huser');
  if (hu) { if (ME) { hu.textContent = ME.name + ' · ' + ({dehyar: 'مدیر سیستم', clerk: 'کاربر دهیاری', council: 'عضو شورا'}[ME.role] || ''); hu.classList.remove('hide'); } else hu.classList.add('hide'); }
};
var _render0 = render;
render = function () {
  v6meta().then(function () {
    if (tab === 'dash') return v6Dash();
    if (tab === 'personnel') return v6Personnel();
    if (tab === 'finance' && v6ok('finance')) { var r0 = v6List('FN'); setTimeout(v6BankStmt, 0); return r0; }
    if (tab === 'households') return v6List('HH');   /* سازگاری: خانوارها اکنون سربرگ «بانک اهالی و خانوارها» است */
    if (tab === 'budget' && v6ok('finance')) return v6BudgetPage();
    if (V6MODTAB[tab]) return v6List(V6MODTAB[tab]);
    if (tab === 'cashbox') return v6Cash();
    if (tab === 'payroll') return v6Payroll();
    if (tab === 'assets') return v6Assets();
    if (tab === 'map') return v6Map();
    if (tab === 'reports') return v6Reports();
    if (tab === 'resolutions') return v6Resolutions();
    _render0();
    if (tab === 'letters') $('v').insertAdjacentHTML('afterbegin', '<div class="card"><button class="b" style="margin-top:0" onclick="go(\'new\')">+ نامه جدید</button></div>');
    if (tab === 'letters') { $('v').insertAdjacentHTML('afterbegin', '<div id="v6charts"></div>'); v6SectionCharts('letters'); }
    if (tab === 'new') v6LetterOrgs();
    if (tab === 'council' && !(window.csub === 'r')) $('v').insertAdjacentHTML('afterbegin', '<div class="card"><button class="b s" style="margin:0" onclick="go(\'resolutions\')">مذاکرات، رأی‌گیری، پیوست‌ها و گزارش مصوبات</button></div>');
    if (tab === 'set') { ['fp0', 'fp1', 'fp2'].forEach(function (i) { var e = $(i); if (e) { e.dataset.money = 1; v6Money(e); } }); v6SetExtras(); }
    if (tab === 'residents' && v6ok('residents')) { $('v').insertAdjacentHTML('afterbegin', '<div id="v6charts"></div>'); v6SectionCharts('residents'); }
  });
};
var _vPF0 = vPF;
vPF = function (id) { _vPF0(id); v6PermitPanel(); };
var _val0 = val;
val = function (i) { var v = _val0(i), e = $(i); return e && e.dataset && e.dataset.money != null ? en(v).replace(/[^0-9]/g, '') : v; };

/* ---------- هزارگان ---------- */
function v6Money(el) {
  var pos = el.selectionStart || 0, left = en(el.value.slice(0, pos)).replace(/\D/g, '').length;
  var d = en(el.value).replace(/\D/g, '');
  var f = d ? fa(String(parseInt(d, 10)).replace(/\B(?=(\d{3})+(?!\d))/g, '٬')) : '';
  if (f === el.value) return;
  el.value = f;
  var p = 0, seen = 0;
  if (left) { for (var i = 0; i < f.length; i++) { if (/[۰-۹0-9]/.test(f[i])) { seen++; if (seen === left) { p = i + 1; break; } } } if (!p) p = f.length; }
  try { el.setSelectionRange(p, p); } catch (e) {}
}
document.addEventListener('input', function (e) { if (e.target && e.target.dataset && e.target.dataset.money != null) v6Money(e.target); });

/* ---------- ساعت هدر ---------- */
var V6WD = ['شنبه', 'یکشنبه', 'دوشنبه', 'سه‌شنبه', 'چهارشنبه', 'پنجشنبه', 'جمعه'];
function v6Clock() {
  var el = $('hclock'); if (!el) return;
  var j = (typeof today === 'function' && today()) || '';
  function fa_(s) { return String(s).replace(/\d/g, function (d) { return '۰۱۲۳۴۵۶۷۸۹'[d]; }); }
  var now = new Date();
  var hh = ('0' + now.getHours()).slice(-2), mm = ('0' + now.getMinutes()).slice(-2);
  var wd = V6WD[(now.getDay() + 1) % 7];
  el.textContent = wd + ' ' + (j ? fa_(j) + '  |  ' : '') + 'ساعت ' + fa_(hh + ':' + mm);
}
setInterval(v6Clock, 20000);
setTimeout(v6Clock, 300);

/* ---------- نمودارهای SVG (بدون کتابخانه خارجی؛ راست‌به‌چپ و فارسی) ---------- */
var V6PAL = ['#2563eb', '#f59e0b', '#10b981', '#8b5cf6', '#14b8a6', '#eab308', '#ef4444', '#1d4ed8', '#ec4899', '#0ea5e9'];
var V6MSH = ['فرور', 'ارد', 'خرد', 'تیر', 'مرد', 'شهر', 'مهر', 'آبان', 'آذر', 'دی', 'بهمن', 'اسفند'];
function v6Short(lab, i, n) { return n >= 10 && V6MSH[i] ? V6MSH[i] : String(lab); }
function v6Scale(mx) { return mx >= 1e9 ? [1e9, 'میلیارد'] : mx >= 1e6 ? [1e6, 'میلیون'] : mx >= 1e3 ? [1e3, 'هزار'] : [1, '']; }
function v6Compact(v) {
  v = +v || 0; var a = Math.abs(v);
  if (a >= 1e9) return fa((v / 1e9).toFixed(1).replace(/\.?0+$/, '')) + ' میلیارد';
  if (a >= 1e6) return fa(Math.round(v / 1e6)) + ' میلیون';
  if (a >= 1e3) return fa(Math.round(v / 1e3)) + ' هزار';
  return fa(Math.round(v));
}
function v6BarSVG(d, W, H) {
  W = W || 640; H = H || 240;
  var labels = d.labels || [], sers = d.series || [], pad_l = 66, pad_r = 12, top = 26, bottom = H - 36;
  var plot_w = W - pad_l - pad_r, n = labels.length || 1;
  var mx = 1, s, i;
  for (s = 0; s < sers.length; s++) for (i = 0; i < (sers[s].values || []).length; i++) mx = Math.max(mx, sers[s].values[i] || 0);
  var nice = mx * 1.08, sc = v6Scale(nice), g = '';
  for (i = 0; i < 5; i++) {
    var yy = bottom - (bottom - top) * i / 4;
    g += '<line x1="' + pad_l + '" y1="' + yy + '" x2="' + (W - pad_r) + '" y2="' + yy + '" stroke="#c7d8ee" stroke-dasharray="3,3"/>';
    var rv = nice * i / 4 / sc[0];
    var rvl = Math.abs(rv - Math.round(rv)) < 0.05 ? fa(Math.round(rv)) : fa((+rv.toFixed(1)));
    g += '<text x="' + (pad_l - 7) + '" y="' + (yy + 4) + '" text-anchor="end" font-size="10" fill="#64748b">' + rvl + '</text>';
  }
  if (sc[1]) g += '<text x="8" y="' + (top + 4) + '" font-size="10" fill="#64748b">(' + sc[1] + ')</text>';
  var slot = plot_w / n, bw = Math.min(slot / (sers.length + 1.4), 26);
  for (i = 0; i < n; i++) {
    var cx = W - pad_r - slot * (i + 0.5);
    for (s = 0; s < sers.length; s++) {
      var v = (sers[s].values || [])[i] || 0, bh = (bottom - top) * (v / nice), off = (s - (sers.length - 1) / 2) * (bw + 2);
      if (bh > 0.5) g += '<rect x="' + (cx + off - bw / 2) + '" y="' + (bottom - bh) + '" width="' + bw + '" height="' + bh + '" rx="3" fill="' + (sers[s].color || V6PAL[s]) + '"/>';
    }
    g += '<text x="' + cx + '" y="' + (H - 16) + '" text-anchor="middle" font-size="10" fill="#1e3a5f">' + esc(fa(v6Short(labels[i], i, n))) + '</text>';
  }
  var lg = sers.filter(function (x) { return x.name; }).map(function (x, k) { return '<span><i style="background:' + (x.color || V6PAL[k]) + '"></i>' + esc(x.name) + '</span>'; }).join('');
  return '<svg viewBox="0 0 ' + W + ' ' + H + '" xmlns="http://www.w3.org/2000/svg">' + g + '</svg>' + (lg ? '<div class="lg">' + lg + '</div>' : '');
}
function v6DonutSVG(d, W, H) {
  W = W || 220; H = H || 220;
  var total = 0, i;
  for (i = 0; i < (d.values || []).length; i++) total += d.values[i] || 0;
  if (!total) return '<div class="empty">داده‌ای ثبت نشده است</div>';
  var R = Math.min(W, H) / 2 - 10, cx = W / 2, cy = H / 2, r = R * 0.62, C = 2 * Math.PI * r, acc = 0, segs = '';
  for (i = 0; i < d.values.length; i++) {
    var frac = d.values[i] / total, seg = segs + '';
    var dash = C * frac, off = C * acc;
    segs += '<circle cx="' + cx + '" cy="' + cy + '" r="' + r + '" fill="none" stroke="' + V6PAL[i % V6PAL.length] + '" stroke-width="' + (R - r) + '" stroke-dasharray="' + dash + ' ' + (C - dash) + '" stroke-dashoffset="' + off + '" transform="rotate(-90 ' + cx + ' ' + cy + ')"/>';
    acc += frac;
  }
  var center = d.center ? '<text x="' + cx + '" y="' + cy + '" text-anchor="middle" font-size="20" font-weight="700" fill="#1e3a5f">' + esc(String(d.center)) + '</text>' : '';
  var lg = '<div class="v6-donutlg">' + d.labels.map(function (lab, k) {
    return '<div><span class="sq"><i style="background:' + V6PAL[k % V6PAL.length] + '"></i>' + esc(fa(lab)) + '</span><span>' + v6Compact(d.values[k]) + '</span></div>';
  }).join('') + '</div>';
  return '<div class="v6-donutwrap"><svg viewBox="0 0 ' + W + ' ' + H + '" xmlns="http://www.w3.org/2000/svg">' + segs + center + '</svg>' + lg + '</div>';
}
function v6HBarSVG(d) {
  return '<div>' + (d.items || []).map(function (it, k) {
    var v = Math.max(0, Math.min(100, it.value || 0));
    var col = v >= 90 ? '#10b981' : v >= 25 ? '#2563eb' : '#f59e0b';
    return '<div class="v6-hbar"><span class="lb">' + esc(fa(it.label)) + '</span><span class="bar"><i style="width:' + v + '%;background:' + col + '"></i></span><span class="vv">' + fa(Math.round(v)) + '٪</span></div>';
  }).join('') + '</div>';
}
function v6ChartCard(d) {
  if (!d) return '';
  var inner = d.kind === 'donut' ? v6DonutSVG(d) : d.kind === 'hbar' ? v6HBarSVG(d) : v6BarSVG(d);
  return '<div class="v6-chart"><h3>' + esc(d.title || '') + '</h3>' + inner + (d.total ? '<div class="hint">' + esc(d.total) + '</div>' : '') + '</div>';
}
function v6ChartsRow(charts) { return '<div class="v6-charts">' + (charts || []).slice(0, 3).map(v6ChartCard).join('') + '</div>'; }
function v6SectionCharts(section) {
  var host = $('v6charts');
  if (!host) return;
  fetch('/api/v6/charts?section=' + encodeURIComponent(section)).then(function (r) { return r.json(); }).then(function (j) {
    if (!host) return;
    if (!(j.charts && j.charts.length)) { host.innerHTML = ''; return; }
    host.innerHTML = '<div class="card"><div class="v6-chead" onclick="v6SecCharts()" style="cursor:pointer"><b>' + (V6.chOpen === false ? '▸' : '▾') + ' نمودارهای این بخش</b><small class="hint" style="margin:0 8px">برای جمع یا باز کردن کلیک کنید</small></div><div class="v6-cbody"' + (V6.chOpen === false ? ' style="display:none"' : '') + '>' + v6ChartsRow(j.charts) + '</div></div>';
  }).catch(function () {});
}
function v6SecCharts() {
  V6.chOpen = V6.chOpen === false;
  document.querySelectorAll('.v6-cbody').forEach(function (b) { b.style.display = V6.chOpen ? '' : 'none'; });
  document.querySelectorAll('.v6-chead b').forEach(function (b) { b.textContent = (V6.chOpen ? '▾ ' : '▸ ') + b.textContent.slice(2); });
}

/* ---------- داشبورد ---------- */
var V6CARDS = [['open_todos', 'برنامه‌های باز', 'todo'], ['residents', 'اهالی', 'residents'], ['properties', 'املاک', 'properties'], ['permits', 'پرونده‌های پروانه', 'permit'],
  ['letters', 'نامه‌ها', 'letters'], ['open_complaints', 'درخواست/شکایت باز', 'complaints'], ['open_projects', 'پروژه‌های در جریان', 'projects'],
  ['active_contracts', 'قراردادهای فعال', 'contracts'], ['open_referrals', 'ارجاعات باز', 'referrals'], ['outstanding_loans', 'امانت‌های برنگشته', 'assets']];
function v6Dash() {
  fetch('/api/v6/dash').then(function (r) { return r.json(); }).then(function (d) {
    /* ---------- کارت‌های آماری (مطابق تصاویر) ---------- */
    var kpi = d.kpi || {}, charts = d.charts || [];
    function money(v) { try { return fa(String(Math.round(+v || 0)).replace(/\B(?=(\d{3})+(?!\d))/g, '٬')); } catch (e) { return fa(0); } }
    var cnt = d.counts || {};
    var K = [
      {cls: 'g', ico: '🪙', lab: 'موجودی حساب‌ها', num: money(kpi.balance), unit: 'ریال (درآمد − هزینه)', tab: 'finance'},
      {cls: 'b', ico: '📈', lab: 'درآمد ماه جاری', num: money(kpi.month_income), unit: 'ریال', tab: 'finance'},
      {cls: 'o', ico: '💸', lab: 'هزینه ماه جاری', num: money(kpi.month_expense), unit: 'ریال', tab: 'finance'},
      {cls: 'p', ico: '🏗️', lab: 'پروژه‌های فعال', num: fa(kpi.active_projects || 0), unit: 'مورد', tab: 'projects'},
      {cls: 't', ico: '👥', lab: 'درخواست‌های مردمی', num: fa(kpi.open_requests || 0), unit: 'مورد باز', tab: 'complaints'},
      {cls: 'b', ico: '👨‍👩‍👧‍👦', lab: 'اهالی ثبت‌شده', num: fa(cnt.residents || 0), unit: 'نفر', tab: 'residents'},
      {cls: 'g', ico: '🏠', lab: 'خانوارها', num: fa(cnt.households || 0), unit: 'خانوار', tab: 'households'},
      {cls: 'p', ico: '📄', lab: 'پرونده‌های پروانه', num: fa(cnt.permits || 0), unit: 'پرونده', tab: 'permit'},
      {cls: 'o', ico: '✉️', lab: 'نامه‌ها', num: fa(cnt.letters || 0), unit: 'نامه', tab: 'letters'},
      {cls: 't', ico: '📝', lab: 'قراردادهای فعال', num: fa(cnt.active_contracts || 0), unit: 'قرارداد', tab: 'contracts'}
    ];
    var h = '<div class="v6-kpis">' + K.filter(function (c) { return v6ok(c.tab); }).map(function (c) {
      return '<div class="v6-kpi ' + c.cls + '" onclick="go(\'' + c.tab + '\')"><div class="txt"><div class="lab">' + c.lab + '</div><div class="num">' + c.num + '</div><div class="unit">' + c.unit + '</div></div><div class="ico">' + c.ico + '</div></div>';
    }).join('') + '</div>';
    /* ---------- نمودارهای داشبورد (زیر هشدارها و برنامه‌ها قرار می‌گیرند؛ داده‌ها الان خوانده می‌شوند) ---------- */
    var bar = charts.filter(function (c) { return c.kind === 'bar'; })[0];
    var donut = charts.filter(function (c) { return c.kind === 'donut'; })[0];
    var dashCharts = '';
    if (bar || donut) {
      dashCharts += '<div class="v6-charts" style="grid-template-columns:2fr 1fr">';
      if (bar) dashCharts += v6ChartCard(bar);
      if (donut) dashCharts += v6ChartCard(donut);
      dashCharts += '</div>';
    }
    /* ---------- اطلاعیه‌ها و هشدارها ---------- */
    h += '<div class="card"><b>📣 اطلاعیه‌ها و هشدارها</b>' + (d.alerts.length ? d.alerts.map(function (a, i) {
      return '<div class="v6-al ' + a.level + '" onclick="v6Alert(' + i + ')">' + (a.level === 'danger' ? '⛔ ' : a.level === 'warn' ? '⚠ ' : 'ℹ ') + esc(a.text) + '</div>';
    }).join('') : '<p class="hint">هشداری وجود ندارد؛ همه‌چیز مرتب است.</p>') + '</div>';
    /* ---------- برنامه‌ها و یادآورها ---------- */
    h += '<div class="card"><b>برنامه‌ها و یادآورها</b> <button class="b" onclick="v6Open(\'TD\',0)">+ برنامه جدید</button>';
    var groups = [['امروز', d.todo.today], ['پیش‌رو (۷ روز آینده)', d.todo.soon], ['منقضی‌شده و انجام‌نشده (۱۴ روز اخیر)', d.todo.expired]], n = 0;
    groups.forEach(function (g) {
      if (!g[1].length) return;
      h += '<p class="hint" style="margin:10px 0 0"><b>' + g[0] + '</b></p>';
      g[1].forEach(function (t) {
        n++;
        h += '<div class="v6-todo"><span class="t">' + (g[0].indexOf('منقضی') === 0 ? '⛔ ' : '• ') + fa(t.date) + (t.time ? ' ساعت ' + fa(t.time) : '') + ' — <b>' + esc(t.title) + '</b>' +
          (t.place ? ' <small>(' + esc(t.place) + ')</small>' : '') + '</span>' +
          (g[0].indexOf('منقضی') === 0 ? '<button class="b s" onclick="v6Todo(' + t.id + ',\'tomorrow\')">موکول به فردا</button>' :
            '<button class="b" onclick="v6Todo(' + t.id + ',\'done\')">انجام شد</button><button class="b s" onclick="v6Todo(' + t.id + ',\'tomorrow\')">فردا</button><button class="b s" onclick="v6Todo(' + t.id + ',\'week\')">هفته بعد</button>') +
          '<button class="b s" onclick="v6Todo(' + t.id + ',\'cancel\')">لغو</button><button class="b s" onclick="v6Open(\'TD\',' + t.id + ')">ویرایش</button></div>';
      });
    });
    h += (n ? '<p class="hint">برنامه‌هایی که تاریخشان گذشته و اقدامی روی آن‌ها ثبت نشده، خودکار «منقضی» می‌شوند.</p>' : '<p class="hint">برنامه‌ای برای امروز و هفته‌ی پیش‌رو ثبت نشده است.</p>') + '</div>';
    /* ---------- نمودارها زیر هشدارها و برنامه‌ها؛ جمع‌شدنی با فلش ---------- */
    if (dashCharts) {
      h += '<div class="card"><div class="v6-chead" onclick="v6DashCharts()" style="cursor:pointer"><b>' + (V6.chOpen === false ? '▸' : '▾') + ' نمودارهای داشبورد</b><small class="hint" style="margin:0 8px">برای جمع یا باز کردن کلیک کنید</small></div><div id="v6dashcharts"' + (V6.chOpen === false ? ' style="display:none"' : '') + '>' + dashCharts + '</div></div>';
    }
    V6.alerts = d.alerts;
    $('v').innerHTML = h;
  });
}
function v6Alert(i) { var a = V6.alerts[i]; if (a) v6Goto(a.tab, a.id); }
function v6DashCharts() { V6.chOpen = V6.chOpen === false; var b = $('v6dashcharts'); if (b) b.style.display = V6.chOpen ? '' : 'none'; }
function v6Todo(id, act) { v6api('todo', {id: id, action: act}).then(function (j) { if (j.ok === false) return v6err(j); pull().then(v6Dash); }); }
function v6Goto(t, id, kind) {
  if (!v6ok(t)) return;
  if (id == null) return go(t);
  if (t === 'residents') { tab = t; nav(); return vResident(id); }
  if (t === 'permit') { tab = t; nav(); return vPF(id); }
  if (t === 'letters') return go('new', id);
  if (t === 'council') { tab = t; nav(); return kind === 'R' ? vR(id) : vS(id); }
  go(t, id);
}

/* ---------- فهرست عمومی ماژول‌ها ---------- */
function v6List(key) {
  var s = V6.meta.schemas[key];
  if (!s) { $('v').innerHTML = '<div class="card">دسترسی به این بخش مجاز نیست.</div>'; return; }
  var st = s.status ? '<select id="v6st" onchange="v6Fill(\'' + key + '\')"><option value="">همه وضعیت‌ها</option>' + (s.fields.filter(function (f) { return f.key === s.status; })[0].choices.map(function (c) { return '<option>' + esc(c) + '</option>'; }).join('')) + '</select>' : '';
  $('v').innerHTML = '<div id="v6charts"></div><div class="card"><div class="v6-toolbar"><input id="v6q" placeholder="جستجو در ' + esc(s.title) + '..." oninput="v6Fill(\'' + key + '\')">' + st + '</div>' +
    '<button class="b" onclick="v6Open(\'' + key + '\',0)">+ ' + esc(s.singular) + ' جدید</button><button class="b s" onclick="v6ExportList(\'' + key + '\')">خروجی Excel</button> <small id="v6cnt" class="hint"></small></div><div class="card v6-scroll" id="v6tbl"></div>';
  if (key === 'FN' && v6ok('finance')) {
    var ch = $('v6charts');
    if (ch) ch.insertAdjacentHTML('afterend', '<div id="v6bs" style="margin-top:8px"></div>');
    else $('v').insertAdjacentHTML('afterbegin', '<div id="v6bs" style="margin-top:8px"></div>');
  }
  v6SectionCharts(tab);
  v6Fill(key).then(function () { if (editId != null && editId !== 0) { var id = editId; editId = null; v6Open(key, id); } });
}
function v6Fill(key) {
  var q = val('v6q'), st = $('v6st') ? $('v6st').value : '';
  return fetch('/api/v6/list?key=' + key + '&q=' + encodeURIComponent(q) + '&status=' + encodeURIComponent(st)).then(function (r) { return r.json(); }).then(function (j) {
    if (!$('v6tbl')) return;
    $('v6cnt').textContent = 'تعداد: ' + fa(j.total);
    $('v6tbl').innerHTML = j.rows.length ? '<table class="v6-tbl"><tr>' + j.cols.map(function (c) { return '<th>' + esc(c) + '</th>'; }).join('') + '<th>هشدار</th></tr>' +
      j.rows.map(function (r) { return '<tr class="v6-row' + (r.flag ? ' warn' : '') + '" onclick="v6Open(\'' + key + '\',' + r.id + ')">' + r.cells.map(function (c) { return '<td>' + esc(c) + '</td>'; }).join('') + '<td>' + (r.flag ? '<span class="v6-flag">' + esc(r.flag) + '</span>' : '') + '</td></tr>'; }).join('') + '</table>' : '<div class="empty">موردی ثبت نشده است.</div>';
  });
}
function v6ExportList(key) {
  var s = V6.meta.schemas[key], q = val('v6q');
  // خروجی فهرست با همان فیلتر: از گزارش عمومی ماژول استفاده می‌کنیم
  fetch('/api/v6/list?key=' + key + '&q=' + encodeURIComponent(q) + '&status=' + encodeURIComponent($('v6st') ? $('v6st').value : '')).then(function (r) { return r.json(); }).then(function (j) {
    var rows = [j.cols.concat(['هشدار'])].concat(j.rows.map(function (r) { return r.cells.concat([r.flag]); }));
    var csv = '\ufeff' + rows.map(function (r) { return r.map(function (c) { return '"' + String(c).replace(/"/g, '""') + '"'; }).join(','); }).join('\n');
    var a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([csv], {type: 'text/csv'})); a.download = s.title + '.csv'; document.body.appendChild(a); a.click(); a.remove();
  });
}

/* ---------- فرم رکورد ---------- */
function v6Fmt(v) { var d = en(String(v == null ? '' : v)).replace(/\D/g, ''); return d ? fa(String(parseInt(d, 10)).replace(/\B(?=(\d{3})+(?!\d))/g, '٬')) : ''; }
function v6Field(f, val, titles) {
  var k = f.kind, a = ' data-k="' + f.key + '" data-kind="' + k + '"', lab = '<label>' + esc(f.label) + (f.required ? ' <span class="v6-req">*</span>' : '') + '</label>', inp;
  val = val == null ? '' : val;
  if (k === 'multi') { inp = '<textarea' + a + ' style="min-height:70px">' + esc(val) + '</textarea>'; return '<div class="wide">' + lab + inp + '</div>'; }
  if (k === 'date') inp = '<input' + a + ' data-dp="1" readonly placeholder="انتخاب تاریخ" value="' + esc(fa(val)) + '">';
  else if (k === 'time') inp = '<input' + a + ' data-time="1" inputmode="numeric" maxlength="5" placeholder="۱۴:۳۰" value="' + esc(fa(val)) + '">';
  else if (k === 'choice') inp = '<select' + a + '><option></option>' + f.choices.concat(val && f.choices.indexOf(val) < 0 ? [val] : []).map(function (c) { return '<option' + (c === val ? ' selected' : '') + '>' + esc(c) + '</option>'; }).join('') + '</select>';
  else if (k === 'bool') inp = '<input type="checkbox"' + a + (String(val) === '1' ? ' checked' : '') + '>';
  else if (k === 'link') { var skey = (typeof V6.cur !== 'undefined' && V6.cur && V6.cur.schema) ? (V6.cur.schema.key || '') : ''; inp = '<div class="v6-lk" data-skey="' + skey + '" data-fkey="' + f.key + '"><input class="v6-lkin" data-list="' + f.link + '" placeholder="جستجو و انتخاب..." autocomplete="off" value="' + esc((titles || {})[f.link + ':' + val] || '') + '" oninput="v6Link(this)" onfocus="v6Link(this)"><input type="hidden"' + a + ' value="' + esc(val) + '"><div class="v6-dd" style="display:none"></div></div>'; }
  else if (k === 'money') inp = '<input' + a + ' data-money="1" inputmode="numeric" value="' + esc(v6Fmt(val)) + '">';
  else inp = '<input' + a + (f.ro ? ' readonly placeholder="پس از ذخیره خودکار داده می‌شود"' : '') + (f.hint ? ' placeholder="' + esc(f.hint) + '"' : '') + ' value="' + esc(k === 'int' || k === 'pct' ? fa(val) : val) + '">';
  return '<div>' + lab + inp + '</div>';
}
var V6LK = null;
function v6Link(el) {
  clearTimeout(V6LK);
  var dd = el.parentNode.querySelector('.v6-dd'), hid = el.parentNode.querySelector('input[type=hidden]');
  if (!el.value.trim()) hid.value = '';
  V6LK = setTimeout(function () {
    fetch('/api/v6/links?list=' + el.dataset.list + '&q=' + encodeURIComponent(el.value)).then(function (r) { return r.json(); }).then(function (rows) {
      dd.innerHTML = rows.map(function (r) {
        return '<div data-id="' + r.id + '"><b>' + esc(r.title) + '</b>' + (r.sub ? '<br><small class="hint" style="font-size:11px">' + esc(r.sub) + '</small>' : '') + '</div>';
      }).join('') || '<div>موردی نیست</div>';
      dd.style.display = 'block';
      dd.onclick = function (e) { var t = e.target.closest('[data-id]') || e.target; if (t.dataset && t.dataset.id) { hid.value = t.dataset.id; el.value = t.querySelector('b') ? t.querySelector('b').textContent : t.textContent; dd.style.display = 'none'; v6Sum(); v6LinkChosen(el, hid.value); } };
    });
  }, 180);
}
document.addEventListener('click', function (e) { if (!e.target.classList || !e.target.classList.contains('v6-lkin')) document.querySelectorAll('.v6-dd').forEach(function (d) { d.style.display = 'none'; }); });

/* پس از انتخاب فرد از فهرست لینک: اگر فرم پرسنل باشد مشخصات از بانک اهالی خودکار پر می‌شود */
function v6LinkChosen(el, rid) {
  var wrap = el.closest ? (el.closest('.v6-lk') || el.parentNode || el) : el;
  var fkey = wrap.dataset ? wrap.dataset.fkey : '', skey = wrap.dataset ? wrap.dataset.skey : '';
  if (skey !== 'PS' || fkey !== 'resident' || !rid) return;
  var r = (db.H || []).filter(function (x) { return String(x.id) == String(rid); })[0];
  if (!r) return;
  var map = {name: r.name || '', family: r.family || '', nid: r.nid || '', phone: r.mobile || ''};
  Object.keys(map).forEach(function (k) {
    var e = document.querySelector('#v6form [data-k="' + k + '"]');
    if (e && map[k]) { e.value = fa(k == 'nid' || k == 'phone' ? map[k] : map[k]); e.dispatchEvent(new Event('input', {bubbles: true})); }
  });
}
function v6Read(root, fields, rec) {
  fields.forEach(function (f) {
    var e = root.querySelector('[data-k="' + f.key + '"]');
    if (!e || f.ro) return;
    var v;
    if (f.kind === 'bool') v = e.checked ? '1' : '';
    else if (f.kind === 'money') v = en(e.value).replace(/\D/g, '');
    else if (f.kind === 'int' || f.kind === 'pct') v = en(e.value).replace(/[^0-9.\-]/g, '');
    else if (f.kind === 'date') v = en(e.value).trim();
    else if (f.kind === 'time') v = v6TimeNorm(e.value);
    else v = e.value.trim();
    rec[f.key] = v;
  });
}
function v6Collect() {
  var c = V6.cur, root = $('v6form'), rec = Object.assign({}, c.rec);
  v6Read(root, c.schema.fields, rec);
  c.schema.subs.forEach(function (sub) {
    rec[sub.key] = [].map.call(root.querySelectorAll('.v6-srow[data-sub="' + sub.key + '"]'), function (r) {
      var row = {id: +r.dataset.id}; v6Read(r, sub.fields, row); return row;
    });
  });
  return rec;
}
function v6SubRow(sub, row, titles) {
  return '<div class="v6-srow" data-sub="' + sub.key + '" data-id="' + row.id + '"><div class="v6-f">' + sub.fields.map(function (f) { return v6Field(f, row[f.key], titles); }).join('') +
    '</div><button class="b d" onclick="v6DelRow(this)">حذف ردیف</button></div>';
}
function v6AddRow(subKey) {
  var sub = V6.cur.schema.subs.filter(function (s) { return s.key === subKey; })[0], row = {id: Date.now() + Math.floor(Math.random() * 1000)};
  sub.fields.forEach(function (f) { row[f.key] = f.default; });
  $('v6sub_' + subKey).insertAdjacentHTML('beforeend', v6SubRow(sub, row, {}));
}
function v6DelRow(b) { if (confirm('این ردیف حذف شود؟')) { var r = b.parentNode; r.parentNode.removeChild(r); v6Sum(); } }
var V6T = null;
function v6Sum() {
  clearTimeout(V6T);
  V6T = setTimeout(function () {
    if (!V6.cur || !$('v6form')) return;
    v6api('summary', {key: V6.cur.schema.key, record: v6Collect()}).then(function (j) { if ($('v6sum')) $('v6sum').textContent = (j.summary || []).join('\n'); });
  }, 300);
}
function v6Atts() {
  var c = V6.cur;
  $('v6atts').innerHTML = (c.rec.atts || []).map(function (a, i) {
    return '<div class="it"><span>' + esc(a.name) + ' <small>' + fa(a.date || '') + ' · ' + fa(Math.max(1, Math.round((a.size || 0) / 1024))) + ' کیلوبایت</small></span><span><a class="b s" style="text-decoration:none;display:inline-block;padding:4px 10px" href="/api/att?id=' + a.id + '" download="' + esc(a.name) + '">باز کردن</a><button class="b d" onclick="v6DelAtt(' + i + ')">حذف</button></span></div>';
  }).join('') || '<div class="hint">پیوستی ثبت نشده است.</div>';
}
function v6AddAtt(inp) {
  var f = inp.files[0]; if (!f) return;
  fetch('/api/att?name=' + encodeURIComponent(f.name), {method: 'POST', body: f}).then(function (r) { if (!r.ok) return r.text().then(function (t) { throw new Error(t); }); return r.json(); }).then(function (a) {
    V6.cur.rec.atts.push({id: a.id, name: a.name, size: a.size, date: today(), by: ME.name}); V6.cur.added.push(a.id); inp.value = ''; v6Atts();
  }).catch(function (e) { alert('افزودن پیوست ناموفق بود: ' + e.message); });
}
function v6DelAtt(i) { if (!confirm('این پیوست حذف شود؟')) return; var a = V6.cur.rec.atts.splice(i, 1)[0]; V6.cur.deleted.push(a.id); v6Atts(); }
function v6Close(saved) {
  var c = V6.cur;
  if (c) (saved ? c.deleted : c.added).forEach(function (id) { fetch('/api/att?id=' + id, {method: 'DELETE'}); });
  V6.cur = null; var m = $('v6modal'); if (m) m.remove();
}
function v6Open(key, id, prefill) {
  var s = V6.meta.schemas[key];
  fetch('/api/v6/' + (id ? 'get?key=' + key + '&id=' + id : 'get?key=' + key)).then(function (r) { return r.json(); }).then(function (j) {
    if (j.errors) return v6err(j);
    var rec = j.record; if (prefill) Object.assign(rec, prefill); rec.atts = rec.atts || [];
    V6.cur = {schema: s, rec: rec, is_new: !!j.new, added: [], deleted: []};
    s.subs.forEach(function (sub) { rec[sub.key] = rec[sub.key] || []; });
    var h = '<div class="v6-back" id="v6modal"><div class="v6-box"><h3>' + (j.new ? esc(s.singular) + ' جدید' : 'ویرایش ' + esc(s.singular)) + '</h3><div id="v6form" oninput="v6Sum()" onchange="v6Sum()"><div class="v6-f">' +
      s.fields.map(function (f) { return v6Field(f, rec[f.key], j.titles); }).join('') + '</div><div class="v6-sum" id="v6sum">' + esc((j.summary || []).join('\n')) + '</div>' +
      s.subs.map(function (sub) { return '<div class="v6-sub"><b>' + esc(sub.label) + '</b><div id="v6sub_' + sub.key + '">' + rec[sub.key].map(function (r) { return v6SubRow(sub, r, j.titles); }).join('') + '</div><button class="b s" onclick="v6AddRow(\'' + sub.key + '\')">+ افزودن ردیف</button></div>'; }).join('') +
      (s.attachments ? '<div class="v6-sub"><b>پیوست‌ها</b><div id="v6atts"></div><input type="file" onchange="v6AddAtt(this)"></div>' : '') + '</div>' +
      '<div><button class="b" onclick="v6Save()">ذخیره</button><button class="b s" onclick="v6Close(false)">انصراف</button>' +
      (!j.new && ME.role === 'dehyar' ? '<button class="b d" onclick="v6Del()">حذف</button>' : '') +
      (!j.new && s.referral ? '<button class="b s" onclick="v6Refer()">ارجاع این مورد</button>' : '') +
      (!j.new && key === 'CP' && ME.role === 'dehyar' ? '<button class="b s" onclick="v6ToCouncil()">ارجاع به شورا</button>' : '') +
      (!j.new && key === 'PR' ? '<button class="b s" onclick="v6PropHist()">پرونده‌ها و سوابق ملک</button>' : '') + '</div>' +
      (j.history && j.history.length ? '<div class="v6-sub"><b>سوابق تغییرات</b>' + j.history.map(function (e) { return '<div class="hint">' + fa(e.date) + ' ' + fa(e.time || '') + ' · ' + esc(e.user || '') + ' · ' + ({add: 'افزودن', edit: 'ویرایش', del: 'حذف'}[e.op] || '') + '</div>'; }).join('') + '</div>' : '') +
      '<div id="v6extra"></div></div></div>';
    document.body.insertAdjacentHTML('beforeend', h);
    if (s.attachments) v6Atts();
    if (key === 'PY' && id) $('v6form').insertAdjacentHTML('afterbegin', '<div class="card" style="margin-bottom:6px"><button class="b s" style="margin:0" onclick="window.open(\'/api/v6/payroll/slip?id=' + id + '\',\'_blank\')">🖨 نمایش و چاپ فیش این فرد</button></div>');
    if (key === 'PR') $('v6form').insertAdjacentHTML('afterbegin', '<div class="card" style="margin-bottom:6px"><button class="b s" style="margin:0" onclick="v6PropFromMap()">📍 انتخاب ملک از روی نقشه (پر شدن خودکار مختصات)</button></div>');
  });
}
function v6Save() {
  var c = V6.cur, rec = v6Collect();
  if (c.schema.key === 'CP' && (rec.status === 'انجام شد' || rec.status === 'مختومه / رد') && !String(rec.result || '').trim() && !confirm('برای وضعیت نهایی، «نتیجه اقدامات» ثبت نشده است. همین‌طور ذخیره شود؟')) return;
  v6api('save', {key: c.schema.key, record: rec, is_new: c.is_new}).then(function (j) {
    if (!j.ok) return v6err(j);
    v6Close(true); pull().then(function () { render(); });
  });
}
function v6Del() { var c = V6.cur; if (!confirm('این ' + c.schema.singular + ' به «حذف شده‌ها» منتقل شود؟ از تنظیمات ← حذف شده‌ها قابل بازگرداندن است و حذف قطعی فقط از آنجا انجام می‌شود.')) return; v6api('delete', {key: c.schema.key, id: c.rec.id}).then(function (j) { if (!j.ok) return v6err(j); v6Close(true); pull().then(render); }); }
function v6Refer() {
  var c = V6.cur, rec = v6Collect(), kinds = {PR: 'ملک', PJ: 'پروژه', CT: 'قرارداد', CP: 'درخواست / شکایت'}, title = (rec.no || '') + ' ' + (rec.title || rec.subject || rec.name || '');
  v6Close(false);
  v6Open('WF', 0, {ref_kind: kinds[c.schema.key] || 'سایر', ref_id: rec.id, from_: ME.name, ref_title: title.trim(), subject: 'پیگیری: ' + title.trim()});
}
function v6ToCouncil() { var c = V6.cur; if (!confirm('یک درخواست در بخش «شورا» با همین موضوع ثبت شود؟')) return; v6api('cp/to_council', {id: c.rec.id}).then(function (j) { if (!j.ok) return v6err(j); alert('درخواست در بخش شورا ثبت شد.'); }); }
function v6PropHist() {
  fetch('/api/v6/property/history?id=' + V6.cur.rec.id).then(function (r) { return r.json(); }).then(function (rows) {
    $('v6extra').innerHTML = '<div class="v6-sub"><b>پرونده‌ها و سوابق ملک</b>' + (rows.length ? rows.map(function (r) { return '<div class="it"><span>' + esc(r.kind) + ' — ' + esc(r.title) + '</span><small>' + fa(r.date) + '</small></div>'; }).join('') : '<div class="hint">هنوز سابقه‌ای ندارد.</div>') + '</div>';
  });
}

/* ---------- جستجوی سراسری ---------- */
var V6S = null;
function v6Search() {
  if ($('v6srch')) return;
  document.body.insertAdjacentHTML('beforeend', '<div class="v6-back" id="v6srch"><div class="v6-box"><h3>جستجوی سراسری</h3><input id="v6sq" placeholder="نام، کد ملی، شماره پروانه، پلاک، شماره نامه، موضوع... (حداقل ۲ حرف)" oninput="v6SearchRun()" autofocus><div id="v6sr" style="margin-top:8px"></div><button class="b s" onclick="$(\'v6srch\').remove()">بستن</button></div></div>');
  setTimeout(function () { if ($('v6sq')) $('v6sq').focus(); }, 50);
}
function v6SearchRun() {
  clearTimeout(V6S);
  V6S = setTimeout(function () {
    var q = $('v6sq').value;
    fetch('/api/v6/search?q=' + encodeURIComponent(q)).then(function (r) { return r.json(); }).then(function (rows) {
      V6.sres = rows;
      $('v6sr').innerHTML = rows.length ? rows.map(function (r, i) { return '<div class="it" style="cursor:pointer" onclick="v6SearchGo(' + i + ')"><span><span class="tag">' + esc(r.label) + '</span> ' + esc(r.title) + (r.sub ? ' <small>— ' + esc(r.sub) + '</small>' : '') + '</span></div>'; }).join('') : '<div class="hint">' + (q.trim().length >= 2 ? 'موردی پیدا نشد.' : 'حداقل دو حرف بنویسید.') + '</div>';
    });
  }, 250);
}
function v6SearchGo(i) { var r = V6.sres[i]; $('v6srch').remove(); v6Goto(r.tab, r.id, r.kind); }
document.addEventListener('keydown', function (e) { if ((e.ctrlKey || e.metaKey) && (e.key === 'k' || e.key === 'K') && ME && ME.role !== 'council') { e.preventDefault(); v6Search(); } });

/* ---------- گزارش‌ها ---------- */
function v6Reports() {
  var m = V6.meta, y = today().slice(0, 4);
  $('v').innerHTML = '<div class="card"><b>📊 نمودارهای تحلیلی</b><div class="row"><div><label>انتخاب نمودار</label><select id="v6rchart" onchange="v6RepChart()"></select></div></div><div id="v6chartbox"></div></div>' +
    '<div class="card"><label>گزارش</label><select id="rp" onchange="v6RepParams()">' + m.reports.map(function (r) { return '<option value="' + r.key + '">' + esc(r.title) + '</option>'; }).join('') + '</select>' +
    '<div class="row" id="rpp"><div class="rp-range"><label>از تاریخ</label><input id="rps" data-dp="1" readonly value="' + fa(y + '/01/01') + '"></div><div class="rp-range"><label>تا تاریخ</label><input id="rpe" data-dp="1" readonly value="' + fa(today()) + '"></div>' +
    '<div class="rp-year"><label>سال</label><input id="rpy" value="' + fa(y) + '"></div><div class="rp-days"><label>تا چند روز آینده</label><input id="rpd" value="' + fa(90) + '"></div><div class="rp-text"><label>عبارت جستجو</label><input id="rpt"></div></div>' +
    '<button class="b" onclick="v6RepRun()">نمایش گزارش</button><button class="b s" onclick="v6RepOut(\'xlsx\')">Excel</button><button class="b s" onclick="v6RepOut(\'csv\')">CSV</button><button class="b s" onclick="v6RepOut(\'html\')">چاپ / PDF</button></div><div class="card v6-scroll" id="rpr"></div>';
  v6RepParams();
  fetch('/api/v6/charts?section=reports').then(function (r) { return r.json(); }).then(function (j) {
    V6.rcharts = j.charts || [];
    var sel = $('v6rchart');
    if (sel) sel.innerHTML = V6.rcharts.map(function (c, i) { return '<option value="' + i + '">' + esc(c.title) + '</option>'; }).join('');
    v6RepChart();
  });
}
function v6RepChart() {
  var i = +($('v6rchart') && $('v6rchart').value || 0), box = $('v6chartbox');
  if (box && V6.rcharts && V6.rcharts[i]) box.innerHTML = v6ChartCard(V6.rcharts[i]);
}
function v6RepParams() {
  var r = V6.meta.reports.filter(function (x) { return x.key === $('rp').value; })[0], n = r ? r.needs : [];
  document.querySelectorAll('#rpp>div').forEach(function (d) { var c = d.className.replace('rp-', ''); d.style.display = (c === 'range' ? n.indexOf('range') > -1 : n.indexOf(c) > -1) ? '' : 'none'; });
  $('rpr').innerHTML = '';
}
function v6RepQS() { return 'key=' + $('rp').value + '&start=' + encodeURIComponent(en($('rps').value)) + '&end=' + encodeURIComponent(en($('rpe').value)) + '&year=' + encodeURIComponent(en($('rpy').value)) + '&days=' + encodeURIComponent(en($('rpd').value)) + '&text=' + encodeURIComponent($('rpt').value); }
function v6RepRun() {
  fetch('/api/v6/report?' + v6RepQS()).then(function (r) { return r.json(); }).then(function (j) {
    if (j.errors) return v6err(j);
    $('rpr').innerHTML = '<b>' + esc(j.title) + '</b><table class="v6-tbl"><tr>' + j.headers.map(function (h) { return '<th>' + esc(h) + '</th>'; }).join('') + '</tr>' + j.rows.map(function (r) { return '<tr>' + r.map(function (c) { return '<td>' + esc(c) + '</td>'; }).join('') + '</tr>'; }).join('') + '</table>' + j.notes.map(function (n) { return '<p class="hint">' + esc(n) + '</p>'; }).join('');
  });
}
function v6RepOut(f) { window.open('/api/v6/report?' + v6RepQS() + '&fmt=' + f, '_blank'); }

/* ---------- تنخواه‌گردان ---------- */
function v6Cash() {
  fetch('/api/v6/cash').then(function (r) { return r.json(); }).then(function (j) {
    if (j.errors) return v6err(j);
    var K = {fund: 'شارژ', expense: 'هزینه', return: 'برگشت وجه'}, t = j.totals, cats = ['عمومی', 'خرید ملزومات', 'حمل‌ونقل', 'تعمیرات', 'پذیرایی', 'خدمات', 'سایر'];
    $('v').innerHTML = '<div id="v6charts"></div><div class="card"><b>تنخواه‌گردان</b><p class="hint">موجودی: <b>' + v6Fmt(j.balance) + '</b> ریال · شارژها: ' + v6Fmt(t.fund) + ' · هزینه‌ها: ' + v6Fmt(t.expense) + ' · برگشت: ' + v6Fmt(t['return']) + '</p>' +
      '<div class="v6-f"><div><label>نوع گردش</label><select id="cxk"><option value="expense">هزینه</option><option value="fund">شارژ تنخواه</option><option value="return">برگشت وجه</option></select></div>' +
      '<div><label>مبلغ (ریال)</label><input id="cxa" data-money="1" inputmode="numeric"></div><div><label>شرح</label><input id="cxd"></div>' +
      '<div><label>دسته هزینه</label><select id="cxc">' + cats.map(function (c) { return '<option>' + c + '</option>'; }).join('') + '</select></div>' +
      '<div><label>تاریخ</label><input id="cxt" data-dp="1" readonly value="' + fa(today()) + '"></div><div><label>پرداخت‌کننده/دریافت‌کننده</label><input id="cxp"></div>' +
      '<div><label>وضعیت مدرک</label><select id="cxm"><option>دارای فاکتور</option><option>دارای رسید</option><option selected>فاقد مدرک</option></select></div><div><label>توضیحات</label><input id="cxn"></div></div>' +
      '<button class="b" onclick="v6CashAdd()">ثبت گردش</button></div><div class="card v6-scroll"><table class="v6-tbl"><tr><th>نوع</th><th>تاریخ</th><th>شرح</th><th>دسته</th><th>مبلغ (ریال)</th><th>مدرک</th><th></th></tr>' +
      j.rows.map(function (x) { return '<tr><td>' + (K[x.kind] || '—') + '</td><td>' + fa(x.date) + '</td><td>' + esc(x.description) + '</td><td>' + esc(x.category || '') + '</td><td>' + v6Fmt(x.amount) + '</td><td>' + esc(x.document_status || '') + '</td><td><button class="b d" onclick="v6CashDel(' + x.id + ')">حذف</button></td></tr>'; }).join('') + '</table></div>';
  v6SectionCharts('cashbox');
  });
}
function v6CashAdd() {
  v6api('cash/add', {kind: $('cxk').value, amount: en($('cxa').value).replace(/\D/g, ''), desc: $('cxd').value, cat: $('cxc').value, date: en($('cxt').value), payee: $('cxp').value, doc: $('cxm').value, note: $('cxn').value}).then(function (j) { if (!j.ok) return v6err(j); pull().then(v6Cash); });
}
function v6CashDel(id) { if (confirm('این گردش حذف شود؟')) v6api('cash/del', {id: id}).then(function () { pull().then(v6Cash); }); }

/* ---------- صورتحساب بانکی و مغایرت‌گیری (بخش امور مالی) ---------- */
function v6BankStmt() {
  if (!$('v6bs')) return;
  fetch('/api/v6/bankstmt').then(function (r) { return r.json(); }).then(function (j) {
    var host = $('v6bs'); if (!host) return;
    var t = j.totals || {};
    function rows() {
      return j.rows.map(function (r) {
        return '<tr' + (r.status === 'مغایرت' ? ' class="warn"' : '') + '><td>' + fa(r.date) + '</td><td>' + fa(r.time || '') + '</td><td>' + esc(r.desc || '—') + '</td>' +
          '<td>' + (r.credit ? v6Fmt(r.credit) : '') + '</td><td>' + (r.debit ? v6Fmt(r.debit) : '') + '</td><td>' + esc(r.category || '') + '</td>' +
          '<td>' + (r.status === 'تطبیق شده' ? 'تطبیق با سند ' + esc(r.match_no || '') : 'مغایرت') + '</td><td>' + esc(r.account || '') + '</td>' +
          '<td><button class="b s" onclick="v6BsEdit(' + r.id + ')">ویرایش</button>' +
          (r.status === 'تطبیق شده' ? '<button class="b s" onclick="v6BsUnlink(' + r.id + ')">قطع تطبیق</button>' :
            '<button class="b s" onclick="v6BsMatch(' + r.id + ')">تطبیق دستی</button><button class="b s" onclick="v6BsConvert(' + r.id + ')">تبدیل به سند</button>') +
          '<button class="b d" onclick="v6BsDel(' + r.id + ')">حذف</button></td></tr>';
      }).join('');
    }
    host.innerHTML = '<div class="card"><b>صورتحساب بانک و مغایرت‌گیری</b>' +
      '<p class="hint">جمع بستانکار: <b>' + v6Fmt(t.credit) + '</b> · جمع بدهکار: <b>' + v6Fmt(t.debit) + '</b> · خالص: <b>' + v6Fmt(t.net) + '</b> ریال · تعداد: ' + fa(t.count) + ' · تطبیق‌شده: ' + fa(t.matched) + ' · مغایرت: ' + fa(t.unmatched) + '</p>' +
      '<p class="hint">ستون‌های فایل: تاریخ، زمان، شرح، مبلغ، بستانکار، بدهکار. پس از ورود، هر ردیف قابل ویرایش است؛ برای واریز بدون شرح، شرح و سرفصل را مشخص و سپس مغایرت‌گیری کنید.</p>' +
      '<button class="b s" onclick="location.href=\'/api/v6/bankstmt/sample\'">دریافت فایل نمونه (Excel)</button>' +
      '<button class="b" onclick="$(\'v6bsf\').click()">بارگذاری فایل صورتحساب</button>' +
      '<button class="b s" onclick="v6BsAdd()">افزودن ردیف دستی</button>' +
      '<button class="b s" onclick="v6BsAuto()">تطبیق خودکار</button>' +
      '<button class="b s" onclick="location.href=\'/api/v6/bankstmt/export\'">خروجی Excel</button>' +
      '<input type="file" id="v6bsf" class="hide" accept=".xlsx,.csv" onchange="v6BsImport(this)"><div class="v6-scroll" style="margin-top:8px"><table class="v6-tbl"><tr><th>تاریخ</th><th>زمان</th><th>شرح</th><th>بستانکار</th><th>بدهکار</th><th>سرفصل</th><th>وضعیت تطبیق</th><th>حساب</th><th></th></tr>' + rows() + '</table></div></div>';
  });
}
function v6BsRefresh() { pull().then(function () { v6BankStmt(); }); }
function v6BsImport(inp) {
  var f = inp.files[0]; if (!f) return;
  f.arrayBuffer().then(function (buf) {
    var u = new Uint8Array(buf), s = ''; for (var i = 0; i < u.length; i += 8192) s += String.fromCharCode.apply(null, u.subarray(i, i + 8192));
    return v6api('bankstmt/import', {b64: btoa(s)});
  }).then(function (j) {
    inp.value = ''; if (!j.ok) return v6err(j);
    alert(fa(j.added) + ' ردیف وارد شد.' + (j.messages.length ? '\n' + j.messages.slice(0, 8).join('\n') : ''));
    v6BsRefresh();
  });
}
function v6BsEdit(id) {
  fetch('/api/v6/bankstmt').then(function (r) { return r.json(); }).then(function (j) {
    var r = j.rows.filter(function (x) { return x.id == id; })[0]; if (!r) return;
    var ov = document.createElement('div'); ov.className = 'v6-back'; ov.id = 'v6bsEdit';
    ov.innerHTML = '<div class="v6-box"><h3>ویرایش ردیف صورتحساب</h3><div class="v6-f">' +
      '<div><label>تاریخ</label><input id="bsd" value="' + esc(r.date || '') + '" placeholder="۱۴۰۴/۰۸/۰۵"></div>' +
      '<div><label>زمان</label><input id="bst" value="' + esc(r.time || '') + '" placeholder="10:25"></div>' +
      '<div class="wide"><label>شرح (برای واریز بدون شرح، شرح را همین‌جا بنویسید)</label><input id="bsx" value="' + esc(r.desc || '') + '"></div>' +
      '<div><label>بستانکار / واریز (ریال)</label><input id="bsc" data-money="1" value="' + fa(r.credit || '') + '"></div>' +
      '<div><label>بدهکار / برداشت (ریال)</label><input id="bsd2" data-money="1" value="' + fa(r.debit || '') + '"></div>' +
      '<div><label>سرفصل درآمد / هزینه</label><select id="bscat"><option value=""></option>' + (j.categories || []).map(function (c) { return '<option' + (c === r.category ? ' selected' : '') + '>' + esc(c) + '</option>'; }).join('') + '</select></div>' +
      '<div><label>حساب</label><select id="bsacc"><option value=""></option>' + (j.accounts || []).map(function (a) { return '<option' + (a === r.account ? ' selected' : '') + '>' + esc(a) + '</option>'; }).join('') + '</select></div></div>' +
      '<button class="b" onclick="v6BsSave(' + id + ')">ذخیره</button><button class="b s" onclick="$(\'v6bsEdit\').remove()">انصراف</button></div>';
    document.body.appendChild(ov);
    ov.querySelectorAll('[data-money]').forEach(function (e) { e.dataset.money = 1; e.addEventListener('input', function () { v6Money(e); }); v6Money(e); });
  });
}
function v6BsSave(id) {
  v6api('bankstmt/save', {id: id, date: en($('bsd').value), time: en($('bst').value), desc: $('bsx').value,
                          credit: en($('bsc').value).replace(/\D/g, ''), debit: en($('bsd2').value).replace(/\D/g, ''),
                          category: $('bscat').value, account: $('bsacc').value}).then(function (j) {
    if (!j.ok) return v6err(j); $('v6bsEdit').remove(); v6BsRefresh();
  });
}
function v6BsAdd() {
  var ov = document.createElement('div'); ov.className = 'v6-back'; ov.id = 'v6bsEdit';
  ov.innerHTML = '<div class="v6-box"><h3>افزودن ردیف صورتحساب</h3><div class="v6-f">' +
    '<div><label>تاریخ</label><input id="bsd" value="' + fa(today()) + '" placeholder="۱۴۰۴/۰۸/۰۵"></div>' +
    '<div><label>زمان</label><input id="bst" value="" placeholder="10:25"></div>' +
    '<div class="wide"><label>شرح</label><input id="bsx" value=""></div>' +
    '<div><label>بستانکار / واریز (ریال)</label><input id="bsc" data-money="1" value=""></div>' +
    '<div><label>بدهکار / برداشت (ریال)</label><input id="bsd2" data-money="1" value=""></div>' +
    '<div><label>سرفصل درآمد / هزینه</label><select id="bscat"><option value=""></option>' + (V6.categories || []).map(function (c) { return '<option>' + esc(c) + '</option>'; }).join('') + '</select></div></div>' +
    '<button class="b" onclick="v6BsAddSave()">ذخیره</button><button class="b s" onclick="$(\'v6bsEdit\').remove()">انصراف</button></div>';
  document.body.appendChild(ov);
  ov.querySelectorAll('[data-money]').forEach(function (e) { e.dataset.money = 1; e.addEventListener('input', function () { v6Money(e); }); });
  fetch('/api/v6/bankstmt').then(function (r) { return r.json(); }).then(function (j) {
    var sel = $('bscat'); if (sel && j.categories) { sel.innerHTML = '<option value=""></option>' + j.categories.map(function (c) { return '<option>' + esc(c) + '</option>'; }).join(''); V6.categories = j.categories; }
    var a = $('bsacc'); if (a && j.accounts) a.innerHTML = '<option value=""></option>' + j.accounts.map(function (x) { return '<option>' + esc(x) + '</option>'; }).join('');
  });
}
function v6BsAddSave() {
  v6api('bankstmt/add', {date: en($('bsd').value), time: en($('bst').value), desc: $('bsx').value,
                         credit: en($('bsc').value).replace(/\D/g, ''), debit: en($('bsd2').value).replace(/\D/g, ''),
                         category: $('bscat').value}).then(function (j) {
    if (!j.ok) return v6err(j); $('v6bsEdit').remove(); v6BsRefresh();
  });
}
function v6BsDel(id) { if (!confirm('این ردیف حذف شود؟')) return; v6api('bankstmt/del', {id: id}).then(function () { v6BsRefresh(); }); }
function v6BsAuto() { v6api('bankstmt/match', {}).then(function (j) { if (!j.ok) return v6err(j); alert(fa(j.matched) + ' ردیف با اسناد مالی تطبیق داده شد.'); v6BsRefresh(); }); }
function v6BsUnlink(id) { v6api('bankstmt/unlink', {id: id}).then(function () { v6BsRefresh(); }); }
function v6BsConvert(id) {
  v6api('bankstmt/convert', {id: id}).then(function (j) {
    if (!j.ok) return v6err(j); alert('سند مالی ' + fa(j.no || '') + ' ساخته و تطبیق داده شد.'); v6BsRefresh();
  });
}
function v6BsMatch(id) {
  fetch('/api/v6/bankstmt').then(function (r) { return r.json(); }).then(function (j) {
    var r = j.rows.filter(function (x) { return x.id == id; })[0]; if (!r) return;
    var ov = document.createElement('div'); ov.className = 'v6-back'; ov.id = 'v6bsEdit';
    var h = '<div class="v6-box"><h3>تطبیق دستی با سند مالی</h3><p class="hint">مبلغ ردیف: ' + v6Fmt(Math.abs(r.net)) + ' ریال — سند مالی درست را انتخاب کنید.</p>' +
      '<label>سند مالی</label><select id="bsfn">' + (db.FN || []).map(function (x) { return '<option value="' + x.id + '">' + esc('سند ' + (x.no || '') + ' · ' + fa(x.date || '') + ' · ' + (x.kind || '') + ' · ' + v6Fmt(x.amount)) + '</option>'; }).join('') + '</select>' +
      '<button class="b" onclick="v6BsLink(' + id + ')">تطبیق</button><button class="b s" onclick="$(\'v6bsEdit\').remove()">انصراف</button></div>';
    ov.innerHTML = h; document.body.appendChild(ov);
  });
}
function v6BsLink(id) { var v = $('bsfn').value; if (!v) return alert('سند مالی انتخاب نشده است.'); v6api('bankstmt/link', {id: id, fn_id: v}).then(function (j) { if (!j.ok) return v6err(j); $('v6bsEdit').remove(); v6BsRefresh(); }); }

/* ---------- اموال و تأسیسات (+ امانت) ---------- */
function v6Assets() {
  v6List('A');
  $('v').insertAdjacentHTML('beforeend', '<div class="card" id="v6loans"></div>');
  v6Loans();
}
function v6Loans() {
  fetch('/api/v6/loans').then(function (r) { return r.json(); }).then(function (j) {
    if (!$('v6loans')) return;
    $('v6loans').innerHTML = '<b>امانت اموال</b><div class="v6-f"><div><label>مال</label><select id="lna">' + j.assets.map(function (a) { return '<option value="' + a.id + '">' + esc(a.name) + (a.code ? ' (' + esc(a.code) + ')' : '') + '</option>'; }).join('') + '</select></div>' +
      '<div><label>تحویل‌گیرنده</label><input id="lnr"></div><div><label>تاریخ تحویل</label><input id="lnh" data-dp="1" readonly value="' + fa(today()) + '"></div><div><label>موعد بازگشت</label><input id="lnd" data-dp="1" readonly placeholder="انتخاب تاریخ"></div><div><label>توضیحات</label><input id="lnn"></div></div>' +
      '<button class="b" onclick="v6LoanAdd()">ثبت امانت</button><table class="v6-tbl"><tr><th>مال</th><th>تحویل‌گیرنده</th><th>تحویل</th><th>موعد</th><th>وضعیت</th><th></th></tr>' +
      j.loans.slice().reverse().map(function (l) { return '<tr' + (l.late ? ' class="warn"' : '') + '><td>' + esc(l.asset) + '</td><td>' + esc(l.receiver) + '</td><td>' + fa(l.handover_date) + '</td><td>' + fa(l.due_date) + '</td><td>' + (l.returned ? 'برگشت‌خورده ' + fa(l.return_date) : l.late ? 'معوق' : 'امانت') + '</td><td>' + (l.returned ? '' : '<button class="b s" onclick="v6LoanRet(' + l.id + ')">ثبت بازگشت</button>') + '</td></tr>'; }).join('') + '</table>';
  });
}
function v6LoanAdd() { v6api('loan/add', {asset_id: +$('lna').value, receiver: $('lnr').value, handover_date: en($('lnh').value), due_date: en($('lnd').value), notes: $('lnn').value}).then(function (j) { if (!j.ok) return v6err(j); v6Loans(); }); }
function v6LoanRet(id) { var d = prompt('تاریخ بازگشت (مثلاً ' + fa(today()) + '):', fa(today())); if (!d) return; v6api('loan/return', {id: id, return_date: en(d)}).then(function (j) { if (!j.ok) return v6err(j); v6Loans(); }); }

/* ---------- انتخاب گیرنده/فرستنده از بانک دستگاه‌ها ---------- */
function v6LetterOrgs() {
  fetch('/api/v6/org_options').then(function (r) { return r.json(); }).then(function (o) {
    if (!o.length) return;
    var opts = '<option value="">— انتخاب از بانک دستگاه‌ها —</option>' + o.map(function (x, i) { return '<option value="' + i + '">' + esc(x.label) + '</option>'; }).join('');
    function add(inputId, key) {
      var e = $(inputId); if (!e || $(inputId + '_org')) return;
      e.insertAdjacentHTML('afterend', '<select id="' + inputId + '_org">' + opts + '</select>');
      $(inputId + '_org').onchange = function () { if (this.value !== '') { e.value = o[+this.value][key]; e.dispatchEvent(new Event('input', {bubbles: true})); } };
    }
    add('w', 'to'); add('senderIn', 'sender');
  });
}

/* ---------- مصوبات، مذاکرات و رأی‌گیری شورا ---------- */
function v6Resolutions() {
  var y = today().slice(0, 4);
  $('v').innerHTML = '<div class="card"><b>جستجو و گزارش مصوبات شورا</b><div class="row"><div><label>از تاریخ</label><input id="rps" data-dp="1" readonly value="' + fa(y + '/01/01') + '"></div><div><label>تا تاریخ</label><input id="rpe" data-dp="1" readonly value="' + fa(today()) + '"></div><div><label>موضوع</label><input id="rpt"></div></div>' +
    '<button class="b" onclick="v6ResRun()">جستجو</button><button class="b s" onclick="v6ResOut(\'xlsx\')">Excel</button><button class="b s" onclick="v6ResOut(\'html\')">چاپ / PDF</button></div><div class="card v6-scroll" id="rpr"></div><div class="card" id="v6ses"></div>';
  v6ResRun();
  fetch('/api/v6/council/session?id=' + ((db.S[0] || {}).id || 0)).then(function (r) { return r.json(); }).then(function (j) {
    $('v6ses').innerHTML = '<b>مذاکرات، رأی‌گیری و پیوست‌های جلسات</b>' + ((j.sessions || []).slice().reverse().map(function (s) { return '<div class="it"><span>جلسه شماره ' + fa(s.no) + ' · ' + fa(s.date) + '</span><button class="b s" onclick="v6SessionExtras(' + s.id + ')">ویرایش</button></div>'; }).join('') || '<div class="hint">جلسه‌ای ثبت نشده است.</div>');
  });
}
function v6ResQS() { return 'key=resolutions&start=' + encodeURIComponent(en($('rps').value)) + '&end=' + encodeURIComponent(en($('rpe').value)) + '&text=' + encodeURIComponent($('rpt').value); }
function v6ResRun() {
  fetch('/api/v6/report?' + v6ResQS()).then(function (r) { return r.json(); }).then(function (j) {
    if (j.errors) return v6err(j);
    $('rpr').innerHTML = '<table class="v6-tbl"><tr>' + j.headers.map(function (h) { return '<th>' + esc(h) + '</th>'; }).join('') + '</tr>' + j.rows.map(function (r) { return '<tr>' + r.map(function (c) { return '<td>' + esc(c) + '</td>'; }).join('') + '</tr>'; }).join('') + '</table>' + j.notes.map(function (n) { return '<p class="hint">' + esc(n) + '</p>'; }).join('');
  });
}
function v6ResOut(f) { window.open('/api/v6/report?' + v6ResQS() + '&fmt=' + f, '_blank'); }
function v6SessionExtras(id) {
  fetch('/api/v6/council/session?id=' + id).then(function (r) { return r.json(); }).then(function (s) {
    if (s.errors) return v6err(s);
    var sub = {key: 'votes', label: 'نتیجه‌ی رأی‌گیری مصوبات', fields: [{key: 'text', label: 'مصوبه (دقیقاً مطابق متن)', kind: 'text', required: true}, {key: 'yes', label: 'موافق', kind: 'int'}, {key: 'no', label: 'مخالف', kind: 'int'}, {key: 'abstain', label: 'ممتنع', kind: 'int'}]};
    V6.cur = {schema: {key: 'S', fields: [], subs: [sub], singular: 'جلسه'}, rec: {id: id, atts: s.atts || [], votes: s.votes || []}, added: [], deleted: [], members: s.members, session: true};
    document.body.insertAdjacentHTML('beforeend', '<div class="v6-back" id="v6modal"><div class="v6-box"><h3>جلسه شماره ' + fa(s.no) + ' · ' + fa(s.date) + '</h3><div class="hint">مصوبه‌ها: ' + (s.res.map(esc).join(' | ') || 'هنوز مصوبه‌ای ثبت نشده') + '</div><div id="v6form"><label>خلاصه‌ی مذاکرات</label><textarea data-k="disc" style="min-height:140px">' + esc(s.disc) + '</textarea>' +
      '<div class="v6-sub"><b>' + sub.label + '</b><div id="v6sub_votes">' + V6.cur.rec.votes.map(function (r) { r.id = r.id || Date.now() + Math.floor(Math.random() * 999); return v6SubRow(sub, r, {}); }).join('') + '</div><button class="b s" onclick="v6AddRow(\'votes\')">+ افزودن ردیف</button></div>' +
      '<div class="v6-sub"><b>پیوست‌ها (اسکن نسخه امضاشده صورتجلسه)</b><div id="v6atts"></div><input type="file" onchange="v6AddAtt(this)"></div></div><button class="b" onclick="v6SaveExtras()">ذخیره</button><button class="b s" onclick="v6Close(false)">انصراف</button></div></div>');
    v6Atts();
  });
}
function v6SaveExtras() {
  var c = V6.cur, root = $('v6form'), votes = [].map.call(root.querySelectorAll('.v6-srow[data-sub="votes"]'), function (r) { var row = {id: +r.dataset.id}; v6Read(r, c.schema.subs[0].fields, row); return row; });
  v6api('council/extras', {id: c.rec.id, disc: root.querySelector('[data-k="disc"]').value, votes: votes, atts: c.rec.atts}).then(function (j) { if (!j.ok) return v6err(j); v6Close(true); pull().then(v6Resolutions); });
}

/* ---------- پروانه: بانک املاک، خروجی کامل/فشرده، آرشیو، کروکی ---------- */
function v6SaveQuiet() {
  if (!pcur.id) {      // پرونده‌ی جدید: خودکار ثبت می‌شود تا کروکی/چاپ بدون خروج از صفحه در دسترس باشد
    pCap(); if (!val('pt') && !String(pcur.title || '').trim()) { alert('ابتدا عنوان پرونده را وارد کنید.'); return Promise.resolve(false); }
    return pull().then(function () {
      pCap(); syncPermitEngineers(); pSetEndDate(); pcur.title = val('pt') || pcur.title; pcur.id = Date.now(); pcur.by = ME ? ME.name : ''; pAuto(); db.P.push(pcur);
      return save();
    }).then(function () { return true; });
  }
  pCap(); syncPermitEngineers(); pcur.title = val('pt') || pcur.title;
  return pull().then(function () { db.P = db.P.map(function (p) { return p.id == pcur.id ? pcur : p; }); return save(); }).then(function () { return true; });
}
function v6PermitPanel() {
  var box = document.createElement('div'); box.className = 'card'; box.id = 'v6pp';
  var first = $('v').firstChild; $('v').insertBefore(box, first);
  if (!pcur.id) { box.innerHTML = '<b>امکانات نسخه ۶ پرونده</b><p class="hint">بانک املاک، PDF کامل و آرشیو، چاپ فشرده و کروکی پس از اولین ذخیره‌ی پرونده فعال می‌شود.</p>'; return; }
  fetch('/api/v6/permit/info?id=' + pcur.id).then(function (r) { return r.json(); }).then(function (i) {
    if (i.errors) { box.innerHTML = ''; return; }
    V6.pinfo = i;
    var forms = i.forms.map(function (f) { return '<option value="' + f.key + '">' + esc(f.title) + '</option>'; }).join('');
    box.innerHTML = '<b>بانک املاک، خروجی‌ها و کروکی</b>' +
      '<div class="row"><div><label>ملک متصل' + (i.property ? ': ' + esc(i.property) : ' (هنوز متصل نشده)') + '</label><select id="v6prop"><option value="">— انتخاب ملک از بانک املاک —</option>' + i.props.map(function (p) { return '<option value="' + p.id + '">' + esc(p.title) + '</option>'; }).join('') + '</select></div></div><button class="b s" onclick="v6PickProp()"' + (i.map_ready ? '' : ' disabled') + '>انتخاب ملک متقاضی از روی نقشه</button>' +
      '<button class="b s" onclick="v6PropApply()">درج مشخصات ملک در پرونده</button><button class="b s" onclick="v6PropSave()">ثبت/به‌روزرسانی ملک در بانک املاک</button>' +
      '<div class="row"><div><label>فرم برای خروجی</label><select id="v6form_sel">' + (forms || '<option value="">فرم متنی انتخاب نشده</option>') + '</select></div></div>' +
      '<button class="b" onclick="v6PermitOut(0)">نمایش نسخه کامل</button><button class="b s" onclick="v6PermitArchive()">ذخیره نسخه کامل در آرشیو</button><button class="b s" onclick="v6PermitOut(1)">چاپ نسخه فشرده</button>' +
      '<p class="hint">نسخه کامل: همه گزینه‌ها و ردیف‌ها. نسخه فشرده: فقط اطلاعات تکمیل‌شده و گزینه انتخاب‌شده، یک صفحه‌ی خوانا. برای PDF از «چاپ / ذخیره PDF» مرورگر استفاده کنید.</p>' +
      '<b>کروکی</b><p class="hint">' + (i.map_ready ? 'کروکی به‌صورت برش‌خورده اطراف ملک ساخته می‌شود.' : 'نقشه پایه یا کالیبراسیون در تنظیمات نسخه‌ی دسکتاپ انجام نشده است.') + '</p>' +
      '<button class="b s" onclick="v6CroqModal(\'exact\')"' + (i.map_ready ? '' : ' disabled') + '>کروکی دقیق از مختصات پرونده</button><button class="b s" onclick="v6CroqModal(\'approx\')"' + ((i.base_image || i.base_vector) ? '' : ' disabled') + '>کروکی تقریبی (کلیک روی نقشه)</button><button class="b s" onclick="v6PickCoords()"' + (i.map_ready ? '' : ' disabled') + '>تعیین مختصات ملک روی نقشه (۴ گوشه)</button>' +
      (i.croq1 ? ' <a href="/api/img?id=' + i.croq1 + '" target="_blank">کروکی تقریبی ثبت‌شده</a>' : '') + (i.croq ? ' <a href="/api/img?id=' + i.croq + '" target="_blank">کروکی دقیق ثبت‌شده</a>' : '') +
      '<b style="display:block;margin-top:10px">آرشیو نسخه‌ها</b>' + (i.archive.length ? i.archive.slice().reverse().map(function (a) { return '<div class="it"><span>' + esc(a.form) + ' · نسخه ' + fa(a.version) + ' · ' + fa(a.date) + ' · ' + esc(a.by || '') + '</span><a class="b s" style="text-decoration:none;display:inline-block;padding:4px 10px" href="/api/att?id=' + a.id + '" download="' + esc(a.name) + '">باز کردن</a></div>'; }).join('') : '<div class="hint">هنوز نسخه‌ای در آرشیو نیست.</div>');
  });
}
function v6PermitOut(compact) {
  v6SaveQuiet().then(function (ok) { if (!ok) return; var f = $('v6form_sel').value; if (!f) return alert('یک فرم متنی انتخاب کنید.'); window.open('/api/v6/permit/page?id=' + pcur.id + '&form=' + encodeURIComponent(f) + '&compact=' + compact, '_blank'); });
}
function v6PermitArchive() {
  v6SaveQuiet().then(function (ok) { if (!ok) return; var f = $('v6form_sel').value; if (!f) return alert('یک فرم متنی انتخاب کنید.'); v6api('permit/archive', {id: pcur.id, form: f}).then(function (j) { if (!j.ok) return v6err(j); alert('نسخه ' + fa(j.entry.version) + ' در آرشیو ذخیره شد.'); pull().then(function () { vPF(pcur.id); }); }); });
}
function v6PropApply() { var p = $('v6prop').value; if (!p) return alert('ملکی انتخاب نشده است.'); v6SaveQuiet().then(function (ok) { if (!ok) return; v6api('permit/property', {id: pcur.id, action: 'apply', prop_id: +p}).then(function (j) { if (!j.ok) return v6err(j); alert(j.msg); pull().then(function () { vPF(pcur.id); }); }); }); }
function v6PropSave() { v6SaveQuiet().then(function (ok) { if (!ok) return; v6api('permit/property', {id: pcur.id, action: 'save'}).then(function (j) { if (!j.ok) return v6err(j); alert(j.msg); pull().then(function () { vPF(pcur.id); }); }); }); }

/* رندر کروکی روی canvas از چیدمان سرور (همان هندسه‌ی نسخه‌ی دسکتاپ) */
function v6Draw(img, lay, vec) {
  var cv = document.createElement('canvas'), W = lay.size[0], H = lay.size[1], c = cv.getContext('2d');
  cv.width = W; cv.height = H; c.fillStyle = '#fff'; c.fillRect(0, 0, W, H);
  if (vec) v6DrawVec(c, lay, vec); else c.drawImage(img, lay.crop[0], lay.crop[1], lay.crop[2], lay.crop[3], 0, 0, W, H);
  c.font = 'bold ' + Math.max(18, Math.round(W / 55)) + 'px Vazirmatn,"B Nazanin",Tahoma'; c.textAlign = 'center'; c.textBaseline = 'middle';
  lay.prims.forEach(function (p) {
    if (p[0] === 'poly') { c.beginPath(); p[1].forEach(function (q, i) { i ? c.lineTo(q[0], q[1]) : c.moveTo(q[0], q[1]); }); c.closePath(); c.fillStyle = 'rgba(255,210,0,.18)'; c.fill(); c.strokeStyle = p[2]; c.lineWidth = Math.max(3, W / 400); c.stroke(); }
    else if (p[0] === 'dot') { c.beginPath(); c.arc(p[1], p[2], p[3], 0, 7); c.fillStyle = p[4]; c.fill(); c.strokeStyle = '#1565c0'; c.lineWidth = 2; c.stroke(); }
    else if (p[0] === 'label') { String(p[3]).split('\n').forEach(function (t, i, a) { var y = p[2] + (i - (a.length - 1) / 2) * 30; c.lineWidth = 5; c.strokeStyle = 'rgba(255,255,255,.9)'; c.strokeText(t, p[1], y); c.fillStyle = p[4]; c.fillText(t, p[1], y); }); }
    else if (p[0] === 'north') { var x = p[1], y = p[2], vx = p[3], vy = p[4]; c.strokeStyle = '#111'; c.lineWidth = Math.max(4, W / 300); c.beginPath(); c.moveTo(x, y); c.lineTo(x + vx, y + vy); c.stroke(); var nx = -vy / 70, ny = vx / 70; c.fillStyle = '#111'; c.beginPath(); c.moveTo(x + vx, y + vy); c.lineTo(x + vx * .7 + nx * 10, y + vy * .7 + ny * 10); c.lineTo(x + vx * .7 - nx * 10, y + vy * .7 - ny * 10); c.fill(); c.fillText('شمال', x + vx, y + vy - 24); }
    else if (p[0] === 'scalebar') { c.strokeStyle = '#111'; c.lineWidth = Math.max(5, W / 250); c.beginPath(); c.moveTo(p[1], p[2]); c.lineTo(p[1] + p[3], p[2]); c.stroke(); c.fillStyle = '#111'; c.textAlign = 'left'; c.fillText(p[4], p[1], p[2] - 24); c.textAlign = 'center'; }
  });
  // کنترل خالی نبودن تصویر پیش از ذخیره
  // نمونه‌برداری شبکه‌ای دوبعدی (روش قبلی با گام ثابت روی آرایه، روی ابعاد خاص فقط یک ستون را می‌دید و کروکی سالم را «سفید» می‌پنداشت)
  var d = c.getImageData(0, 0, W, H).data, n = 0, s = 0, s2 = 0, sx = Math.max(1, Math.floor(W / 48)), sy = Math.max(1, Math.floor(H / 36));
  for (var yy = 0; yy < H; yy += sy) for (var xx = 0; xx < W; xx += sx) { var i = (yy * W + xx) * 4, g = .3 * d[i] + .59 * d[i + 1] + .11 * d[i + 2]; s += g; s2 += g * g; n++; }
  if (Math.sqrt(s2 / n - (s / n) * (s / n)) < 2.5) throw new Error('تصویر کروکی خالی/سفید شد؛ نقشه پایه یا مختصات را بررسی کنید.');
  return cv;
}
function v6CroqRun(kind, points) {
  return v6api('croq/layout', {id: pcur.id, kind: kind, points: points}).then(function (j) {
    if (!j.ok) { v6err(j); throw 0; }
    if (j.vector) return v6VecLoad().then(function (vec) { return [j, null, vec]; });
    return new Promise(function (res, rej) { var img = new Image(); img.onload = function () { res([j, img]); }; img.onerror = function () { alert('تصویر نقشه پایه بارگذاری نشد.'); rej(); }; img.src = '/api/img?id=' + j.base_id; });
  }).then(function (a) {
    var cv; try { cv = v6Draw(a[1], a[0].layout, a[2]); } catch (e) { alert(e.message); throw 0; }
    return new Promise(function (res) { cv.toBlob(function (b) { res([a[0], b, cv]); }, 'image/jpeg', .88); });
  });
}
function v6Croq(kind, points) {
  v6SaveQuiet().then(function (ok) {
    if (!ok) return;
    v6CroqRun(kind, points).then(function (a) {
      if (!a[1]) return alert('تبدیل کروکی به JPEG ناموفق بود.');
      if (kind === 'approx') v6ApplyFill(a[0]);
      fetch('/api/img', {method: 'POST', body: a[1]}).then(function (r) { return r.json(); }).then(function (img) {
        (V6.fillP || Promise.resolve()).then(function () { V6.fillP = null; return v6api('croq/attach', {id: pcur.id, kind: kind, image_id: img.id, points: points || []}); }).then(function (j) { if (!j.ok) return v6err(j); alert('کروکی (برش‌خورده اطراف ملک) در پرونده ثبت شد.'); pull().then(function () { vPF(pcur.id); }); });
      });
    }).catch(function () {});
  });
}
function v6CroqApprox() {
  var i = V6.pinfo; V6.pts = []; V6.zoom = .5;
  document.body.insertAdjacentHTML('beforeend', '<div class="v6-back" id="v6mapm"><div class="v6-box"><h3>کروکی تقریبی</h3><p class="hint">روی نقشه، چهار گوشه‌ی تقریبی ملک را به‌ترتیب (دور ملک) کلیک کنید.</p>' +
    '<button class="b s" onclick="v6Zoom(1.25)">+</button><button class="b s" onclick="v6Zoom(.8)">−</button><button class="b s" onclick="v6PtsReset()">پاک کردن نقاط</button><div class="v6-map" id="v6mp"><div style="position:relative;display:inline-block" id="v6mw"><img id="v6mi" src="/api/img?id=' + i.base_image + '"></div></div>' +
    '<button class="b" onclick="v6PtsDone()">ساخت و ثبت کروکی</button><button class="b s" onclick="$(\'v6mapm\').remove()">انصراف</button></div></div>');
  var im = $('v6mi'); im.onload = function () { v6Zoom(1); }; im.onclick = function (e) {
    if (V6.pts.length >= 4) return;
    var r = im.getBoundingClientRect(), nx = (e.clientX - r.left) * im.naturalWidth / r.width, ny = (e.clientY - r.top) * im.naturalHeight / r.height;
    V6.pts.push([nx, ny]); v6Dots();
  };
}
function v6Zoom(f) { var im = $('v6mi'); if (!im || !im.naturalWidth) return; V6.zoom = Math.min(3, Math.max(.05, V6.zoom * f)); im.style.width = Math.round(im.naturalWidth * V6.zoom) + 'px'; v6Dots(); }
function v6Dots() { var im = $('v6mi'), w = $('v6mw'); w.querySelectorAll('.v6-dot').forEach(function (d) { d.remove(); }); V6.pts.forEach(function (p, i) { w.insertAdjacentHTML('beforeend', '<span class="v6-dot" style="left:' + p[0] * im.clientWidth / im.naturalWidth + 'px;top:' + p[1] * im.clientHeight / im.naturalHeight + 'px">' + fa(i + 1) + '</span>'); }); }
function v6PtsReset() { V6.pts = []; v6Dots(); }
function v6PtsDone() { if (V6.pts.length !== 4) return alert('دقیقاً چهار گوشه را انتخاب کنید.'); var p = V6.pts.slice(); $('v6mapm').remove(); v6Croq('approx', p); }

/* ---------- نقشه: نمایش، بارگذاری نقشه پایه، نقاط کنترل و کالیبراسیون ---------- */
var V6M = {st: null, zoom: 0.25, mode: ''};
function v6Map() {
  fetch('/api/v6/map/state').then(function (r) { return r.json(); }).then(function (st) {
    V6M.st = st; V6M.mode = '';
    var edit = st.can_edit;
    $('v').innerHTML = '<div class="card"><b>نقشه روستا</b> <small class="hint" id="v6mmsg"></small>' +
      '<div><button class="b s" onclick="v6MZoom(1.25)">+</button><button class="b s" onclick="v6MZoom(.8)">−</button><button class="b s" onclick="v6MFit()">اندازه صفحه</button>' +
      '<label style="display:inline-block;margin:0 10px"><input type="checkbox" id="v6mpoly" checked onchange="v6MDraw()" style="width:auto"> نمایش ملک‌های دارای مختصات (' + fa(st.polygons.length) + ')</label></div>' +
      (st.image_id ? '<div class="v6-map" id="v6mp"><div style="position:relative;display:inline-block" id="v6mw"><img id="v6mi" src="/api/img?id=' + st.image_id + '"><svg id="v6msvg" style="position:absolute;left:0;top:0;width:100%;height:100%;pointer-events:none" viewBox="0 0 ' + st.size[0] + ' ' + st.size[1] + '" preserveAspectRatio="none"></svg></div></div>' :
        '<p class="hint">' + (st.vector ? 'نقشه پایه برداری (DXF/DWG) است؛ نمایش و کالیبراسیون آن در برنامه‌ی دسکتاپ انجام می‌شود. انتخاب ملک و کروکی در بخش پروانه کار می‌کند.' : 'نقشه پایه هنوز بارگذاری نشده است' + (edit ? ' — از بخش کالیبراسیون در پایین بارگذاری کنید.' : '؛ از مسئول برنامه بخواهید.')) + '</p>') + '</div>' +
      (edit ? '<div class="card"><b>نقشه پایه و کالیبراسیون</b>' +
        '<p class="hint">۱) تصویر هوایی را بارگذاری کنید. ۲) حداقل سه نقطه‌ی مشخص و غیرهم‌خط را روی نقشه علامت بزنید و مختصات X/Y آن‌ها را وارد کنید. ۳) سیستم مختصات نقشه و پاسخ بنیاد را جداگانه مشخص و کالیبراسیون را بررسی کنید.</p>' +
        '<label>تصویر نقشه پایه (JPG/PNG؛ با بارگذاری تازه نقاط کنترل پاک می‌شوند)</label><input type="file" accept="image/*" onchange="v6MUpload(this)">' +
        '<div class="row"><div><label>سیستم مختصات نقشه پایه (مثلاً EPSG:32639)</label><input id="v6mcrs" value="' + esc(st.map_crs) + '"></div><div><label>سیستم مختصات پاسخ بنیاد</label><input id="v6mfcrs" value="' + esc(st.foundation_crs) + '"></div></div>' +
        '<button class="b s" onclick="v6MCfg()">ذخیره سیستم مختصات</button>' +
        '<h4 style="margin:12px 0 4px">نقاط کنترل</h4><div id="v6mpts"></div>' +
        '<button class="b" onclick="v6MCtl()"' + (st.image_id ? '' : ' disabled') + '>+ افزودن نقطه کنترل (کلیک روی نقشه)</button><button class="b s" onclick="v6MCheck()">بررسی و ذخیره کالیبراسیون</button><button class="b d" onclick="v6MClear()">پاک کردن همه نقاط</button>' +
        '<p id="v6mcal" class="hint"></p></div>' : '');
    v6MInfo(); v6MPts();
    var im = $('v6mi');
    if (im) { im.onload = function () { v6MFit(); }; im.onclick = v6MClick; }
  });
}
function v6MInfo() {
  var st = V6M.st; if (!$('v6mcal')) return;
  $('v6mcal').textContent = st.message + (st.error != null ? ' · خطای باقیمانده: ' + fa(st.error.toFixed(2)) + ' واحد مختصات' : '');
}
function v6MPts() {
  var st = V6M.st, el = $('v6mpts'); if (!el) return;
  el.innerHTML = st.points.length ? '<table class="v6-tbl"><tr><th>#</th><th>موقعیت روی تصویر</th><th>X</th><th>Y</th><th></th></tr>' + st.points.map(function (p, i) {
    return '<tr><td>' + fa(i + 1) + '</td><td>' + fa(Math.round(p.px)) + '، ' + fa(Math.round(p.py)) + '</td><td>' + fa(p.x) + '</td><td>' + fa(p.y) + '</td><td><button class="b d" onclick="v6MDel(' + i + ')">حذف</button></td></tr>';
  }).join('') + '</table>' : '<p class="hint">هنوز نقطه‌ی کنترلی ثبت نشده است.</p>';
  v6MDraw();
}
function v6MDraw() {
  var st = V6M.st, svg = $('v6msvg'), w = $('v6mw'); if (!svg || !w) return;
  var show = $('v6mpoly') && $('v6mpoly').checked, k = Math.max(st.size[0], st.size[1]) / 900;
  svg.innerHTML = show ? st.polygons.map(function (p) {
    return '<polygon points="' + p.pts.map(function (q) { return q[0].toFixed(1) + ',' + q[1].toFixed(1); }).join(' ') + '" fill="rgba(21,101,192,.25)" stroke="#1565c0" stroke-width="' + (2 * k).toFixed(1) + '" style="pointer-events:all;cursor:pointer" onclick="v6Open(\'PR\',' + p.id + ')"><title>' + esc(p.title) + '</title></polygon>';
  }).join('') : '';
  w.querySelectorAll('.v6-dot').forEach(function (d) { d.remove(); });
  st.points.forEach(function (p, i) { w.insertAdjacentHTML('beforeend', '<span class="v6-dot" style="left:' + (p.px / st.size[0] * 100) + '%;top:' + (p.py / st.size[1] * 100) + '%">' + fa(i + 1) + '</span>'); });
}
function v6MZoom(f) { var im = $('v6mi'); if (!im || !im.naturalWidth) return; V6M.zoom = Math.min(3, Math.max(.03, V6M.zoom * f)); im.style.width = Math.round(im.naturalWidth * V6M.zoom) + 'px'; }
function v6MFit() { var im = $('v6mi'), box = $('v6mp'); if (!im || !im.naturalWidth) return; V6M.zoom = Math.min(1, (box.clientWidth - 4) / im.naturalWidth); im.style.width = Math.round(im.naturalWidth * V6M.zoom) + 'px'; }
function v6MClick(e) {
  if (V6M.mode !== 'ctl') return;
  var im = $('v6mi'), r = im.getBoundingClientRect(), px = (e.clientX - r.left) * im.naturalWidth / r.width, py = (e.clientY - r.top) * im.naturalHeight / r.height;
  var x = prompt('مقدار X (شرقی) این نقطه‌ی کنترل:'); if (x === null) return;
  var y = prompt('مقدار Y (شمالی) این نقطه‌ی کنترل:'); if (y === null) return;
  x = parseFloat(en(x).replace('٫', '.').replace(/[^0-9.\-]/g, '')); y = parseFloat(en(y).replace('٫', '.').replace(/[^0-9.\-]/g, ''));
  if (isNaN(x) || isNaN(y)) return alert('مختصات باید عدد باشد.');
  V6M.mode = ''; im.style.cursor = '';
  v6MPost('point_add', {px: px, py: py, x: x, y: y});
}
function v6MCtl() { V6M.mode = 'ctl'; $('v6mi').style.cursor = 'crosshair'; $('v6mmsg').textContent = ' ← روی محل یک نقطه‌ی مشخص و قابل تشخیص در نقشه کلیک کنید.'; }
function v6MPost(op, body) {
  return v6api('map/' + op, body || {}).then(function (j) { if (!j.ok) return v6err(j); var keepPoly = V6M.st.polygons, keepImg = V6M.st.image_id, keepSize = V6M.st.size; Object.assign(V6M.st, j); V6M.st.polygons = keepPoly; V6M.st.image_id = keepImg; V6M.st.size = keepSize; v6MInfo(); v6MPts(); if ($('v6mmsg')) $('v6mmsg').textContent = ''; return j; });
}
function v6MDel(i) { if (confirm('این نقطه کنترل حذف شود؟')) v6MPost('point_del', {index: i}); }
function v6MClear() { if (confirm('همه‌ی نقاط کنترل پاک شود؟')) v6MPost('points_clear'); }
function v6MCfg() { v6MPost('config', {map_crs: $('v6mcrs').value, foundation_crs: $('v6mfcrs').value}).then(function () { v6Map(); }); }
function v6MCheck() {
  v6MPost('config', {map_crs: $('v6mcrs').value, foundation_crs: $('v6mfcrs').value}).then(function () { return v6MPost('check'); }).then(function () { v6Map(); });
}
function v6MUpload(inp) {
  var f = inp.files[0]; if (!f) return;
  if (V6M.st.points.length && !confirm('با بارگذاری نقشه‌ی تازه، نقاط کنترل فعلی پاک می‌شوند. ادامه می‌دهید؟')) { inp.value = ''; return; }
  var img = new Image();
  img.onload = function () {
    var k = Math.min(1, 4500 / Math.max(img.width, img.height)), cv = document.createElement('canvas'); cv.width = Math.round(img.width * k); cv.height = Math.round(img.height * k);
    cv.getContext('2d').drawImage(img, 0, 0, cv.width, cv.height);
    cv.toBlob(function (b) {
      if (!b) return alert('تبدیل تصویر به JPEG ناموفق بود.');
      fetch('/api/img', {method: 'POST', body: b}).then(function (r) { return r.json(); }).then(function (res) {
        v6api('map/image', {image_id: res.id}).then(function (j) { if (!j.ok) return v6err(j); alert('نقشه پایه ذخیره شد. حالا حداقل سه نقطه کنترل اضافه کنید.'); v6Map(); });
      });
    }, 'image/jpeg', .88);
  };
  img.onerror = function () { alert('فایل به‌عنوان تصویر خوانده نشد.'); };
  img.src = URL.createObjectURL(f);
}


/* ================= نسخه ۷ ================= */
/* ---------- ساعت: دو رقم ساعت، دونقطه‌ی خودکار، دو رقم دقیقه ---------- */
function v6TimeMask(t) { var d = en(t).replace(/\D/g, '').slice(0, 4); return d.length > 2 ? d.slice(0, 2) + ':' + d.slice(2) : d; }
function v6TimeNorm(t) {
  t = en(String(t || '')).trim(); if (!t) return '';
  var h, m, d = t.replace(/\D/g, '');
  if (t.indexOf(':') >= 0) { var q = t.split(':'); h = q[0]; m = q[1]; } else if (d.length === 3 || d.length === 4) { h = d.slice(0, -2); m = d.slice(-2); } else return t;
  h = parseInt(h, 10); m = parseInt(m, 10);
  return (h >= 0 && h < 24 && m >= 0 && m < 60) ? ('0' + h).slice(-2) + ':' + ('0' + m).slice(-2) : t;
}
function v6IsTimeInput(t) {
  if (!t || t.tagName !== 'INPUT' || t.type === 'checkbox' || t.type === 'file' || t.type === 'password') return false;
  if (t.dataset && t.dataset.time != null) return true;
  var lb = t.previousElementSibling;       // قالب‌های نامه/پروانه: برچسب «ساعت ...» درست قبل از ورودی
  return !!(lb && lb.tagName === 'LABEL' && /(^|\s)ساعت(\s|$)/.test(lb.textContent) && !/تاریخ|مدت|مسافت/.test(lb.textContent));
}
document.addEventListener('input', function (e) {
  var t = e.target; if (!v6IsTimeInput(t)) return;
  var m = fa(v6TimeMask(t.value)); if (m !== t.value) { t.value = m; }
});
document.addEventListener('focusout', function (e) {
  var t = e.target; if (!v6IsTimeInput(t) || !t.value) return;
  var n = v6TimeNorm(t.value); if (/^\d\d:\d\d$/.test(n)) t.value = fa(n);
});

/* ---------- مختصات از نقشه: کروکی تقریبی، پروانه، بانک املاک ---------- */
function v6ApplyFill(j) {
  if (j.fill_error) alert('کروکی ساخته شد، ولی مختصات محاسبه نشد: ' + j.fill_error);
  if (!j.fill) return;
  Object.assign(pcur.vals, j.fill);
  db.P = db.P.map(function (p) { return p.id == pcur.id ? pcur : p; });
  V6.fillP = save();
}
function v6PickCorners(cb, title) {
  fetch('/api/v6/map/state').then(function (r) { return r.json(); }).then(function (st) {
    if (!st.image_id && !st.vector) return alert('نقشه پایه بارگذاری نشده است.');
    v6BaseSrc({base_image: st.image_id, base_vector: !!st.vector}).then(function (b) {
      V6.pts = []; V6.zoom = .5; V6.pickCb = cb; V6.k = b.k;
      document.body.insertAdjacentHTML('beforeend', '<div class="v6-back" id="v6mapm"><div class="v6-box"><h3>' + esc(title || 'انتخاب ملک از روی نقشه') + '</h3><p class="hint">چهار گوشه‌ی ملک را به‌ترتیب (دور ملک) کلیک کنید؛ مختصات واقعی خودکار محاسبه می‌شود.</p>' +
        '<button class="b s" onclick="v6Zoom(1.25)">+</button><button class="b s" onclick="v6Zoom(.8)">−</button><button class="b s" onclick="v6PtsReset()">پاک کردن نقاط</button>' +
        '<div class="v6-map" id="v6mp"><div style="position:relative;display:inline-block" id="v6mw"><img id="v6mi" src="' + b.src + '"></div></div>' +
        '<button class="b" onclick="v6PtsDone2()">ثبت مختصات</button><button class="b s" onclick="$(\'v6mapm\').remove()">انصراف</button></div></div>');
      var im = $('v6mi'); im.onload = function () { v6Zoom(1); };
      im.onclick = function (e) {
        if (V6.pts.length >= 4) return;
        var r = im.getBoundingClientRect();
        V6.pts.push([(e.clientX - r.left) * im.naturalWidth / r.width, (e.clientY - r.top) * im.naturalHeight / r.height]); v6Dots();
      };
    }).catch(function () {});
  });
}
function v6PtsDone2() {
  if (V6.pts.length !== 4) return alert('دقیقاً چهار گوشه را انتخاب کنید.');
  v6api('geo/coords', {points: V6.pts.map(function (p) { return [p[0] * V6.k, p[1] * V6.k]; })}).then(function (j) { if (!j.ok) return v6err(j); $('v6mapm').remove(); V6.pickCb(j.fill); });
}
function v6PickCoords(after) {
  v6SaveQuiet().then(function (ok) {
    if (!ok) return;
    v6PickCorners(function (fill) {
      Object.assign(pcur.vals, fill); db.P = db.P.map(function (p) { return p.id == pcur.id ? pcur : p; });
      save().then(function () { if (after) return after(); alert('مختصات چهار گوشه و نقطه‌ی موقعیت ملک در فرم ثبت شد.'); pull().then(function () { vPF(pcur.id); }); });
    }, 'تعیین مختصات ملک متقاضی');
  });
}
function v6PropFromMap() {
  v6PickCorners(function (fill) {
    var map = {xp: 'X نقطه موقعیت ملک', yp: 'Y نقطه موقعیت ملک'};
    for (var i = 1; i <= 4; i++) { map['x' + i] = 'X نقطه ' + fa(i); map['y' + i] = 'Y نقطه ' + fa(i); }
    Object.keys(map).forEach(function (k) { var e = $('v6form') && $('v6form').querySelector('[data-k="' + k + '"]'); if (e && fill[map[k]]) e.value = fill[map[k]]; });
  }, 'انتخاب ملک از روی نقشه (بانک املاک)');
}
function v6PickProp() {
  fetch('/api/v6/map/state').then(function (r) { return r.json(); }).then(function (st) {
    if (!st.image_id && !st.vector) return alert('نقشه پایه بارگذاری نشده است.');
    if (!st.polygons.length) return alert('هنوز ملکی با مختصات کامل در بانک املاک ثبت نشده است (یا نقشه کالیبره نیست)؛ ابتدا مختصات ملک‌ها را وارد کنید.');
    v6BaseSrc({base_image: st.image_id, base_vector: !!st.vector}).then(function (b) {
      var k = Math.max(st.size[0], st.size[1]) / 900;
      document.body.insertAdjacentHTML('beforeend', '<div class="v6-back" id="v6mapm"><div class="v6-box"><h3>انتخاب ملک متقاضی از روی نقشه</h3><p class="hint">روی ملک موردنظر (چندضلعی آبی) کلیک کنید.</p>' +
        '<div class="v6-map" id="v6mp"><div style="position:relative;display:inline-block" id="v6mw"><img id="v6mi" src="' + b.src + '" style="width:1100px">' +
        '<svg style="position:absolute;left:0;top:0;width:100%;height:100%" viewBox="0 0 ' + st.size[0] + ' ' + st.size[1] + '" preserveAspectRatio="none">' + st.polygons.map(function (p) {
          return '<polygon points="' + p.pts.map(function (q) { return q[0].toFixed(1) + ',' + q[1].toFixed(1); }).join(' ') + '" fill="rgba(21,101,192,.3)" stroke="#1565c0" stroke-width="' + (2 * k).toFixed(1) + '" style="cursor:pointer" onclick="v6PropChosen(' + p.id + ')"><title>' + esc(p.title) + '</title></polygon>';
        }).join('') + '</svg></div></div><button class="b s" onclick="$(\'v6mapm\').remove()">انصراف</button></div></div>');
    }).catch(function () {});
  });
}
function v6PropChosen(id) {
  $('v6mapm').remove();
  var sel = $('v6prop'); if (!sel) return;
  sel.value = String(id);
  if (sel.value !== String(id)) return alert('این ملک در فهرست بانک املاک پیدا نشد.');
  if (confirm('مشخصات این ملک در پرونده درج شود؟')) v6PropApply();
}

/* ---------- حقوق و دستمزد ---------- */
var V6MONTHS = ['فروردین', 'اردیبهشت', 'خرداد', 'تیر', 'مرداد', 'شهریور', 'مهر', 'آبان', 'آذر', 'دی', 'بهمن', 'اسفند'];
function v6PayMonth() { return en($('v6py').value).trim() + '/' + ('0' + (($('v6pm').selectedIndex || 0) + 1)).slice(-2); }
function v6Payroll() {
  v6List('PY');
  var y = today().slice(0, 4), mi = (parseInt(today().slice(5, 7), 10) || 1) - 1;
  $('v').insertAdjacentHTML('afterbegin', '<div class="card"><b>فیش‌های حقوقی ماه</b><div class="row"><div><label>سال</label><input id="v6py" value="' + fa(y) + '" maxlength="4" inputmode="numeric"></div><div><label>ماه</label><select id="v6pm">' + V6MONTHS.map(function (m, i) { return '<option' + (i === mi ? ' selected' : '') + '>' + m + '</option>'; }).join('') + '</select></div></div>' +
    '<button class="b" onclick="v6PayGen()">ایجاد فیش این ماه برای همه پرسنل</button><button class="b s" onclick="v6PayRep()">گزارش و فایل Excel لیست حقوق</button>' +
    '<button class="b s" onclick="v6PaySlips()">نمایش و چاپ همه‌ی فیش‌های ماه</button><button class="b s" onclick="v6PaySlipsTpl()">چاپ فیش با قالب Word</button>' +
    '<p class="hint">حقوق، بیمه، مالیات و جریمه‌ها با نرخ‌های «تنظیمات ← حقوق و دستمزد» محاسبه می‌شود؛ تشویقی/تنبیهی هر فیش را داخل خود فیش ثبت کنید. برای چاپ فیش یک نفر، فیش را باز کنید.</p></div>');
}
function v6PayGen() {
  v6api('payroll/generate', {month: v6PayMonth()}).then(function (j) {
    if (!j.ok) return v6err(j);
    alert(j.created ? fa(j.created) + ' فیش جدید ایجاد شد.' : 'فیش این ماه برای همه‌ی پرسنل فعال از قبل وجود دارد (یا پرسنلی ثبت نشده است).');
    pull().then(function () { render(); });
  });
}
function v6PayRep() {
  fetch('/api/v6/payroll/report?month=' + encodeURIComponent(v6PayMonth())).then(function (r) { return r.json(); }).then(function (j) {
    if (j.errors) return v6err(j);
    if (!j.rows.length) return alert('برای این ماه فیشی ثبت نشده است.');
    var t = j.total, rows = j.rows.concat([['جمع', '', '', t.gross, t.insurance, '', t.penalties, t.deductions, t.net]]);
    var csv = '\ufeff' + [j.headers].concat(rows).map(function (r) { return r.map(function (c) { return '"' + String(c).replace(/"/g, '""') + '"'; }).join(','); }).join('\r\n');
    document.body.insertAdjacentHTML('beforeend', '<div class="v6-back" id="v6payrep"><div class="v6-box"><h3>لیست حقوق ' + fa(j.month) + '</h3><div class="v6-scroll"><table class="v6-tbl"><tr>' + j.headers.map(function (h) { return '<th>' + esc(h) + '</th>'; }).join('') + '</tr>' +
      rows.map(function (r) { return '<tr>' + r.map(function (c, i) { return '<td>' + (i > 1 && typeof c === 'number' ? fa(String(c).replace(/\B(?=(\d{3})+(?!\d))/g, '٬')) : esc(c)) + '</td>'; }).join('') + '</tr>'; }).join('') + '</table></div>' +
      '<button class="b" id="v6paycsv">دریافت فایل (Excel/CSV)</button><button class="b s" onclick="$(\'v6payrep\').remove()">بستن</button></div></div>');
    $('v6paycsv').onclick = function () { var a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([csv], {type: 'text/csv;charset=utf-8'})); a.download = 'لیست-حقوق-' + j.month.replace('/', '-') + '.csv'; document.body.appendChild(a); a.click(); a.remove(); };
  });
}

/* ---------- امضاکنندگان (نامه‌ها) ---------- */
function v6Signers() { return (db.cfg && db.cfg.signers) || []; }
function v6SignerDefault() { var l = v6Signers(), d = l.filter(function (s) { return s.default; })[0] || l[0]; return d ? String(d.id) : ''; }
function v6SignerOpts(cur) {
  var l = v6Signers();
  if (!l.length) return '<option value="">— امضاکننده‌ای در تنظیمات تعریف نشده (امضای متنی) —</option>';
  return '<option value="none"' + (cur === 'none' ? ' selected' : '') + '>— بدون امضا —</option>' + l.map(function (s) {
    return '<option value="' + s.id + '"' + (String(cur) === String(s.id) ? ' selected' : '') + '>' + esc(s.name + (s.title ? ' – ' + s.title : '') + (s.default ? '  ★' : '')) + '</option>';
  }).join('');
}
function v6ImgToJpeg(file) {      // PNG شفاف روی زمینه‌ی سفید؛ بیشینه ۹۰۰ پیکسل
  return new Promise(function (res, rej) {
    var img = new Image();
    img.onload = function () {
      var k = Math.min(1, 900 / Math.max(img.width, img.height)), cv = document.createElement('canvas'); cv.width = Math.round(img.width * k); cv.height = Math.round(img.height * k);
      var c = cv.getContext('2d'); c.fillStyle = '#fff'; c.fillRect(0, 0, cv.width, cv.height); c.drawImage(img, 0, 0, cv.width, cv.height);
      cv.toBlob(function (b) { b ? res(b) : rej(); }, 'image/jpeg', .9);
    };
    img.onerror = rej; img.src = URL.createObjectURL(file);
  });
}
function v6SgRender() {
  var el = $('v6sglist'); if (!el) return;
  el.innerHTML = v6Signers().length ? v6Signers().map(function (s) {
    return '<div class="it"><span><b>' + esc(s.name) + '</b> <small>' + esc(s.title || '') + '</small> ' + (s.sig ? '<span class="tag">امضا ✓</span>' : '') + (s.stamp ? '<span class="tag">مهر ✓</span>' : '') + (s.default ? '<span class="tag" style="background:#2e8b57">پیش‌فرض</span>' : '') + '</span>' +
      '<span><button class="b s" onclick="v6SgEdit(' + s.id + ')">ویرایش</button>' + (s.default ? '' : '<button class="b s" onclick="v6SgDef(' + s.id + ')">پیش‌فرض شود</button>') + '<button class="b d" onclick="v6SgDel(' + s.id + ')">حذف</button></span></div>';
  }).join('') : '<p class="hint">هنوز امضاکننده‌ای تعریف نشده است.</p>';
}
function v6SgEdit(id) {
  var s = id ? v6Signers().filter(function (x) { return x.id == id; })[0] : {name: '', title: '', sig: '', stamp: '', default: !v6Signers().length};
  V6.sg = {id: id || 0, sig: s.sig || '', stamp: s.stamp || ''};
  document.body.insertAdjacentHTML('beforeend', '<div class="v6-back" id="v6sgm"><div class="v6-box"><h3>' + (id ? 'ویرایش امضاکننده' : 'امضاکننده‌ی جدید') + '</h3><div class="v6-f"><div><label>نام و نام خانوادگی</label><input id="v6sgn" value="' + esc(s.name) + '"></div><div><label>سمت (مثلاً دهیار)</label><input id="v6sgt" value="' + esc(s.title || '') + '"></div></div>' +
    ['sig|نمونه امضا', 'stamp|نمونه مهر (جدا از امضا)'].map(function (x) { var q = x.split('|'); return '<label>' + q[1] + '</label><div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap"><img id="v6sgp_' + q[0] + '" style="max-height:70px;max-width:160px;border:1px dashed var(--bd);border-radius:8px;background:#fff;' + (V6.sg[q[0]] ? '' : 'display:none') + '" src="' + (V6.sg[q[0]] ? '/api/img?id=' + V6.sg[q[0]] : '') + '"><input type="file" accept="image/*" style="width:auto" onchange="v6SgUp(\'' + q[0] + '\',this)"><button class="b s" style="margin:0" onclick="v6SgClr(\'' + q[0] + '\')">حذف تصویر</button></div>'; }).join('') +
    '<label style="display:flex;gap:8px;align-items:center;color:var(--tx)"><input type="checkbox" id="v6sgd"' + (s.default ? ' checked' : '') + '>امضاکننده‌ی پیش‌فرض نامه‌ها</label><p class="hint">تصویر در محل مارکرهای {{امضا}} و {{مهر}} قالب Word قرار می‌گیرد؛ در نامه‌ی بدون قالب، زیر متن نامه درج می‌شود.</p>' +
    '<button class="b" onclick="v6SgSave()">ذخیره</button><button class="b s" onclick="$(\'v6sgm\').remove()">انصراف</button></div></div>');
}
function v6SgUp(kind, inp) {
  var f = inp.files[0]; if (!f) return;
  v6ImgToJpeg(f).then(function (b) { return fetch('/api/img', {method: 'POST', body: b}); }).then(function (r) { return r.json(); }).then(function (res) {
    V6.sg[kind] = res.id; var p = $('v6sgp_' + kind); p.src = '/api/img?id=' + res.id; p.style.display = '';
  }).catch(function () { alert('بارگذاری تصویر انجام نشد.'); });
}
function v6SgClr(kind) { V6.sg[kind] = ''; var p = $('v6sgp_' + kind); p.style.display = 'none'; p.removeAttribute('src'); }
function v6SgSave() {
  var name = $('v6sgn').value.trim(); if (!name) return alert('نام امضاکننده را وارد کنید.');
  pull().then(function () {
    var l = db.cfg.signers = db.cfg.signers || [], id = V6.sg.id || Date.now(), rec = {id: id, name: name, title: $('v6sgt').value.trim(), sig: V6.sg.sig, stamp: V6.sg.stamp, default: $('v6sgd').checked}, i = l.map(function (x) { return x.id; }).indexOf(id);
    if (i >= 0) l[i] = rec; else l.push(rec);
    if (rec.default || !l.some(function (x) { return x.default; })) l.forEach(function (x) { x.default = x.id === id; });
    return save();
  }).then(function () { $('v6sgm').remove(); v6SgRender(); });
}
function v6SgDef(id) { pull().then(function () { db.cfg.signers.forEach(function (x) { x.default = x.id == id; }); return save(); }).then(v6SgRender); }
function v6SgDel(id) {
  if (!confirm('این امضاکننده حذف شود؟')) return;
  pull().then(function () {
    var l = db.cfg.signers || [], g = l.filter(function (x) { return x.id == id; })[0];
    db.cfg.signers = l.filter(function (x) { return x.id != id; });
    if (db.cfg.signers.length && !db.cfg.signers.some(function (x) { return x.default; })) db.cfg.signers[0].default = true;
    if (g) [g.sig, g.stamp].forEach(function (i) { if (i) fetch('/api/img?id=' + i, {method: 'DELETE'}); });
    return save();
  }).then(v6SgRender);
}

/* ---------- تنظیمات: پیامک، حقوق، پیش‌فرض‌ها، انتقال تنظیمات ---------- */
var V6SMS = {enabled: false, provider: 'kavenegar', api_key: '', sender: '', send_time: '09:00', url: '', method: 'GET', body: '', content_type: 'form', birthday: false,
  birthday_text: 'به نام خدا\nتولدتان مبارک {name} عزیز؛ از طرف دهیاری {village}', reminder: false, reminder_text: 'یادآوری: {title} در تاریخ {date} {time}', reminder_days: 1};
var V6PAY = {days_in_month: 30, daily_hours: 7.33, overtime_factor: 1.4, ins_employee_pct: 7, ins_employer_pct: 23, child_allowance: 0, max_children: 2, tax_exempt: 0, late_factor: 1, absence_extra_factor: 0};
var V6PAYL = {days_in_month: 'روز مبنای ماه', daily_hours: 'ساعت کار روزانه', overtime_factor: 'ضریب اضافه‌کاری', ins_employee_pct: 'بیمه سهم کارمند (درصد)', ins_employer_pct: 'بیمه سهم کارفرما (درصد)',
  child_allowance: 'حق اولاد هر فرزند (ریال)', max_children: 'سقف فرزند مشمول', tax_exempt: 'معافیت ماهانه مالیات (ریال)', late_factor: 'ضریب جریمه تأخیر', absence_extra_factor: 'ضریب کسر اضافه غیبت غیرموجه (هر روز)'};
function v6SetExtras() {
  var c = db.cfg, s = Object.assign({}, V6SMS, c.sms || {}), p = Object.assign({}, V6PAY, c.payroll || {}), br = (p.tax_brackets || []).map(function (b) { return fa(Math.round(b.upto || 0)) + ':' + fa(b.pct); }).join('\n');
  var acc = c.accounts || {dehyari: [], council: []};
  function accRows(kind, rows, label) {
    return '<div class="card"><b>حساب‌های بانکی ' + label + '</b><p class="hint">این حساب‌ها در فیش حقوقی (متغیر {{حساب دهیاری}}) و مغایرت‌گیری صورتحساب بانکی استفاده می‌شوند. برای حساب‌های متعدد چند ردیف ثبت کنید.</p><div id="acc_' + kind + '">' +
      rows.map(function (a, i) {
        return '<div class="v6-todo" data-i="' + i + '">' + ['bank', 'branch', 'no', 'shaba', 'owner'].map(function (k) {
          return '<input data-k="' + k + '" placeholder="' + ({bank: 'بانک', branch: 'شعبه', no: 'شماره حساب', shaba: 'شماره شبا', owner: 'صاحب حساب'})[k] + '" value="' + esc(a[k] || '') + '" style="min-width:150px">';
        }).join('') + '<button class="b d" onclick="this.parentNode.remove()">حذف</button></div>';
      }).join('') +
      '</div><button class="b s" onclick="accAddRow(\'' + kind + '\')">+ افزودن حساب</button><button class="b" onclick="accSave()">ذخیره حساب‌ها</button></div>';
  }
  var h = accRows('dehyari', acc.dehyari || [], 'دهیاری') + accRows('council', acc.council || [], 'شورای اسلامی روستا');
  h += '<div class="card"><b>پیش‌فرض‌ها (کاهش کار تکراری)</b><p class="hint">مقدارهایی که در هر نامه‌ی جدید خودکار پر می‌شوند. امضاکننده‌ی پیش‌فرض را در بخش پایین انتخاب کنید.</p><label>متن پیش‌فرض «پیوست» نامه (مثلاً ندارد)</label><input id="v6defatt" value="' + esc(c.def_att || '') + '"><button class="b" onclick="v6DefSave()">ذخیره پیش‌فرض‌ها</button></div>' +
    '<div class="card"><b>افراد دارای حق امضا (نمونه امضا و مهر)</b><p class="hint">هر نامه هنگام ساخت یکی از این افراد را به‌عنوان امضاکننده می‌گیرد.</p><div id="v6sglist"></div><button class="b" onclick="v6SgEdit(0)">+ افزودن امضاکننده</button></div>' +
    '<div class="card"><b>اتصال به سامانه‌ی پیامکی (API)</b><p class="hint">ارسال خودکار (تبریک تولد اهالی و یادآور برنامه‌ها به مجری) روی سرور و در ساعت تعیین‌شده انجام می‌شود. پیش از استفاده «ارسال آزمایشی» را بزنید. کلید API فقط برای دهیار قابل مشاهده است.</p>' +
    '<label style="display:flex;gap:8px;align-items:center;color:var(--tx)"><input type="checkbox" id="smE"' + (s.enabled ? ' checked' : '') + '>ارسال خودکار فعال باشد</label>' +
    '<div class="row"><div><label>سامانه</label><select id="smP" onchange="v6SmMode()"><option value="kavenegar"' + (s.provider === 'kavenegar' ? ' selected' : '') + '>کاوه‌نگار</option><option value="custom"' + (s.provider === 'custom' ? ' selected' : '') + '>سفارشی (API دلخواه)</option></select></div><div><label>ساعت ارسال روزانه</label><input id="smT" data-time="1" maxlength="5" value="' + fa(s.send_time) + '"></div></div>' +
    '<div class="row"><div><label>کلید API</label><input id="smK" type="password" autocomplete="off" value="' + esc(s.api_key) + '"></div><div><label>شماره‌ی خط ارسال‌کننده</label><input id="smS" value="' + esc(s.sender) + '"></div></div>' +
    '<div id="smC"><label>آدرس API (نشانه‌ها: {to} {text} {sender} {apikey})</label><input id="smU" placeholder="https://example.ir/send?key={apikey}&to={to}&text={text}" value="' + esc(s.url) + '"><div class="row"><div><label>روش</label><select id="smM"><option' + (s.method === 'GET' ? ' selected' : '') + '>GET</option><option' + (s.method === 'POST' ? ' selected' : '') + '>POST</option></select></div><div><label>نوع بدنه (POST)</label><select id="smCT"><option value="form"' + (s.content_type === 'form' ? ' selected' : '') + '>فرم (form)</option><option value="json"' + (s.content_type === 'json' ? ' selected' : '') + '>JSON</option></select></div></div><label>بدنه‌ی درخواست (POST)</label><textarea id="smB" style="min-height:60px" placeholder="to={to}&text={text}&sender={sender}">' + esc(s.body) + '</textarea></div>' +
    '<label style="display:flex;gap:8px;align-items:center;color:var(--tx)"><input type="checkbox" id="smBd"' + (s.birthday ? ' checked' : '') + '>تبریک تولد به اهالی (از تاریخ تولد و شماره‌ی همراه بانک اهالی)</label><label>متن تبریک ({name} {family} {village} {age})</label><textarea id="smBt" style="min-height:60px">' + esc(s.birthday_text) + '</textarea>' +
    '<label style="display:flex;gap:8px;align-items:center;color:var(--tx)"><input type="checkbox" id="smRm"' + (s.reminder ? ' checked' : '') + '>یادآور برنامه‌ها به مجری (در برنامه، «ارسال پیامک یادآور» را تیک بزنید)</label><label>متن یادآور ({title} {date} {time} {place})</label><textarea id="smRt" style="min-height:60px">' + esc(s.reminder_text) + '</textarea><label>ارسال از چند روز قبل از برنامه</label><input id="smRd" value="' + fa(s.reminder_days) + '">' +
    '<button class="b" onclick="v6SmSave()">ذخیره تنظیمات پیامک</button><button class="b s" onclick="v6SmTest()">ارسال آزمایشی</button><button class="b s" onclick="v6SmLog()">گزارش ارسال‌ها</button><div id="smLog"></div></div>' +
    '<div class="card"><b>نرخ‌ها و سیاست‌های حقوق و دستمزد</b><p class="hint">نرخ‌های قانونی هر سال تغییر می‌کنند؛ مقادیر پیش‌فرض فقط نمونه‌اند و باید با مصوبه‌ی سال جاری تطبیق داده شوند. جریمه تأخیر = ساعت تأخیر × نرخ ساعتی × ضریب؛ کسر غیبت غیرموجه علاوه بر حذف حقوق همان روز است.</p><div class="v6-f">' +
    Object.keys(V6PAYL).map(function (k) { return '<div><label>' + V6PAYL[k] + '</label><input data-pk="' + k + '" inputmode="decimal" value="' + fa(p[k]) + '"></div>'; }).join('') + '</div>' +
    '<label style="display:flex;gap:8px;align-items:center;color:var(--tx)"><input type="checkbox" id="pyIR"' + (p.insure_rewards ? ' checked' : '') + '>پاداش مشمول بیمه باشد</label><label>پله‌های مالیات (اختیاری؛ هر خط «سقف ماهانه:درصد»، سقف ۰ = بدون سقف؛ خالی = بدون مالیات)</label><textarea id="pyBr" style="min-height:70px" placeholder="10000000:0&#10;20000000:10&#10;0:20">' + esc(br) + '</textarea><button class="b" onclick="v6PaySave()">ذخیره نرخ‌ها</button></div>' +
    '<div class="card"><b>انتقال تنظیمات به نصب دیگر</b><p class="hint">اطلاعات دهیاری، اعضای شورا، عوارض، نرخ‌های حقوق و تنظیمات پیامک در یک فایل ذخیره می‌شود. شماره‌شمارنده‌ها، تصاویر و کلید API منتقل نمی‌شوند.</p><button class="b s" onclick="location.href=\'/api/v6/settings/export\'">خروجی تنظیمات</button><button class="b s" onclick="$(\'v6setimp\').click()">ورود تنظیمات از فایل</button><input type="file" id="v6setimp" class="hide" accept=".json" onchange="v6SetImport(this)"></div>';
  $('v').insertAdjacentHTML('beforeend', h); v6SgRender(); v6SmMode();
}
function accAddRow(kind) {
  var d = {bank: '', branch: '', no: '', shaba: '', owner: ''}, host = $('acc_' + kind), i = host.querySelectorAll('.v6-todo').length;
  host.insertAdjacentHTML('beforeend', '<div class="v6-todo" data-i="' + i + '">' + ['bank', 'branch', 'no', 'shaba', 'owner'].map(function (k) {
    return '<input data-k="' + k + '" placeholder="' + ({bank: 'بانک', branch: 'شعبه', no: 'شماره حساب', shaba: 'شماره شبا', owner: 'صاحب حساب'})[k] + '" value="" style="min-width:150px">';
  }).join('') + '<button class="b d" onclick="this.parentNode.remove()">حذف</button></div>');
}
function accSave() {
  function collect(kind) {
    return [].map.call($('acc_' + kind).querySelectorAll('.v6-todo'), function (row) {
      var rec = {};
      row.querySelectorAll('input[data-k]').forEach(function (inp) { rec[inp.dataset.k] = inp.value.trim(); });
      return rec;
    }).filter(function (rec) { return Object.keys(rec).some(function (k) { return rec[k]; }); });
  }
  pull().then(function () {
    db.cfg.accounts = {dehyari: collect('dehyari'), council: collect('council')};
    return save();
  }).then(function () { alert('حساب‌های بانکی ذخیره شد.'); });
}
function v6SmMode() { var e = $('smC'); if (e) e.style.display = $('smP').value === 'custom' ? '' : 'none'; }
function v6SmCollect() {
  return {enabled: $('smE').checked, provider: $('smP').value, api_key: $('smK').value.trim(), sender: $('smS').value.trim(), send_time: v6TimeNorm($('smT').value) || '09:00', url: $('smU').value.trim(), method: $('smM').value, content_type: $('smCT').value, body: $('smB').value,
    birthday: $('smBd').checked, birthday_text: $('smBt').value, reminder: $('smRm').checked, reminder_text: $('smRt').value, reminder_days: Math.max(0, parseInt(en($('smRd').value), 10) || 0)};
}
function v6SmSave() { var n = v6SmCollect(); pull().then(function () { db.cfg.sms = Object.assign({}, db.cfg.sms || {}, n); return save(); }).then(function () { alert('تنظیمات پیامک ذخیره شد.'); }); }
function v6SmTest() {
  var to = prompt('شماره‌ی همراه گیرنده (مثلاً ۰۹۱۲۱۲۳۴۵۶۷):'); if (!to) return;
  v6api('sms/test', {to: en(to), sms: v6SmCollect()}).then(function (j) { alert((j.ok ? 'ارسال شد. ' : 'ارسال نشد: ') + (j.detail || (j.errors || []).join('\n') || '')); });
}
function v6SmLog() {
  var l = ((db.cfg.sms || {}).log || []).slice(-40).reverse();
  $('smLog').innerHTML = l.length ? l.map(function (x) { return '<div class="it"><span>' + fa(x.date) + ' · ' + esc(x.kind) + ' · ' + esc(x.to) + '</span><small>' + (x.ok ? 'موفق' : 'ناموفق: ' + esc(x.detail || '')) + '</small></div>'; }).join('') : '<p class="hint">هنوز پیامکی ارسال نشده است.</p>';
}
function v6PaySave() {
  var o = {}, bad = '';
  document.querySelectorAll('[data-pk]').forEach(function (e) { var t = en(e.value).replace(/[,٬]/g, '').replace('٫', '.').trim(), v = t === '' ? V6PAY[e.dataset.pk] : parseFloat(t); if (isNaN(v) || v < 0) bad = V6PAYL[e.dataset.pk]; o[e.dataset.pk] = v; });
  if (bad) return alert('«' + bad + '» باید عدد غیرمنفی باشد.');
  o.days_in_month = Math.round(o.days_in_month) || 30; o.max_children = Math.round(o.max_children); o.insure_rewards = $('pyIR').checked; o.tax_brackets = [];
  var lines = $('pyBr').value.split('\n');
  for (var i = 0; i < lines.length; i++) {
    if (!lines[i].trim()) continue;
    var q = en(lines[i]).replace(/[,٬]/g, '').split(':'), a = parseFloat(q[0]), b = parseFloat(q[1]);
    if (q.length !== 2 || isNaN(a) || isNaN(b)) return alert('پله‌ی مالیات «' + lines[i].trim() + '» درست نیست؛ قالب: سقف:درصد');
    o.tax_brackets.push({upto: a, pct: b});
  }
  pull().then(function () { db.cfg.payroll = o; return save(); }).then(function () { alert('نرخ‌های حقوق ذخیره شد.'); });
}
function v6DefSave() { var v = $('v6defatt').value.trim(); pull().then(function () { db.cfg.def_att = v; return save(); }).then(function () { alert('ذخیره شد.'); }); }
function v6SetImport(inp) {
  var f = inp.files[0]; if (!f) return; if (!confirm('تنظیمات فایل روی تنظیمات فعلی اعمال شود؟')) { inp.value = ''; return; }
  f.text().then(function (t) { return v6api('settings/import', {text: t}); }).then(function (j) { inp.value = ''; if (!j.ok) return v6err(j); alert(fa(j.changed) + ' مورد از تنظیمات به‌روز شد.'); pull().then(function () { render(); }); });
}

/* ---------- کاربران: دسترسی به بخش‌ها ---------- */
var _vUE0 = vUE;
vUE = function (id) {
  _vUE0(id);
  v6meta().then(function (m) {
    var u = id ? (window._us || []).filter(function (x) { return x.id == id; })[0] : {role: 'clerk', perms: null}, have = u.perms || [], card = document.querySelector('#v .card'); if (!card) return;
    var h = '<div id="v6perm" style="margin-top:10px"><b>دسترسی به بخش‌ها</b><p class="hint">فقط برای «کاربر دهیاری». بدون تیک، دسترسی طبق نقش است؛ با تیک، فقط بخش‌های انتخابی باز می‌شوند (داشبورد همیشه باز است).</p>' +
      '<label style="display:flex;gap:8px;align-items:center;color:var(--tx)"><input type="checkbox" id="upc"' + (u.perms ? ' checked' : '') + ' onchange="v6PermState()">دسترسی دستی</label><div class="v6-f" id="upl">' +
      m.sections.map(function (s) { return '<label style="display:flex;gap:8px;align-items:center;color:var(--tx)"><input type="checkbox" class="upk" value="' + s[0] + '"' + (have.indexOf(s[0]) >= 0 ? ' checked' : '') + '>' + esc(s[1]) + '</label>'; }).join('') + '</div>' +
      '<button class="b s" onclick="document.querySelectorAll(\'.upk\').forEach(function(c){c.checked=true})">انتخاب همه</button><button class="b s" onclick="document.querySelectorAll(\'.upk\').forEach(function(c){c.checked=false})">هیچ‌کدام</button></div>';
    var btn = card.querySelector('button.b'); btn.insertAdjacentHTML('beforebegin', h); $('ur').onchange = v6PermState; v6PermState();
  });
};
function v6PermState() {
  var clerk = $('ur') && $('ur').value === 'clerk', on = clerk && $('upc').checked;
  $('upc').disabled = !clerk; document.querySelectorAll('.upk').forEach(function (c) { c.disabled = !on; });
}
saveU = function (id) {
  var b = {name: val('un'), username: val('uu'), role: val('ur'), password: $('up').value};
  if (!b.name || !b.username || (!id && b.password.length < 4)) { alert('نام، نام کاربری و رمز (حداقل ۴ حرف) را وارد کنید.'); return; }
  b.perms = (b.role === 'clerk' && $('upc') && $('upc').checked) ? [].map.call(document.querySelectorAll('.upk:checked'), function (c) { return c.value; }) : null;
  fetch('/api/users' + (id ? '?id=' + id : ''), {method: id ? 'PUT' : 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(b)}).then(function (r) {
    if (!r.ok) return r.text().then(function (t) { alert('ذخیره نشد: ' + t); }); vUsers();
  });
};

/* ================= بخش پروانه ساخت: هماهنگ با Qt ================= */
var pCollapsed = {};
function pCollapse(k) { pCap(); pCollapsed[k] = !pCollapsed[k]; pRender(); }
function pJump(id) { var e = $(id); if (e) e.scrollIntoView({behavior: 'smooth', block: 'start'}); }
function pfBtns(k, label) {
  var h = '<div class="pfbtns"><button class="b s" onclick="pExp(\'' + k + '\')">چاپ / خروجی Word</button>';
  if (String(k)[0] === 't') h += '<button class="b s" onclick="v6PermitFullK(\'' + k + '\')">PDF کامل (آرشیو)</button><button class="b s" onclick="v6PermitOutK(\'' + k + '\',1)">چاپ فشرده</button>';
  var lb = en(label);
  if (/استعلام/.test(lb) || /^\s*فرم\s*1(?![0-9])/.test(lb)) h += '<button class="b s" onclick="v6CroqModal(\'approx\')">کروکی ملک (فرم ۱)</button>';
  else if (/پروانه ساختمان|پروانه ساخت/.test(label)) h += '<button class="b s" onclick="v6CroqModal(\'exact\')">نمایش کروکی دقیق</button>';
  return h + '</div>';
}
function v6PermitOutK(k, compact) {
  v6SaveQuiet().then(function (ok) { if (ok) window.open('/api/v6/permit/page?id=' + pcur.id + '&form=' + encodeURIComponent(k) + '&compact=' + compact, '_blank'); });
}
function v6PermitFullK(k) {
  v6SaveQuiet().then(function (ok) {
    if (!ok) return;
    v6api('permit/archive', {id: pcur.id, form: k}).then(function (j) { if (!j.ok) return v6err(j); window.open('/api/v6/permit/page?id=' + pcur.id + '&form=' + encodeURIComponent(k) + '&compact=0', '_blank'); });
  });
}

/* ---------- استعلام‌ها و ملاحظات پرونده (مثل Qt) ---------- */
var INQ_KINDS = ['بنیاد مسکن', 'منابع طبیعی', 'جهاد کشاورزی', 'آب و فاضلاب', 'برق', 'گاز', 'مخابرات', 'راه و شهرسازی', 'سایر'];
var INQ_STATUS = ['در انتظار پاسخ', 'دریافت شده', 'نیاز به پیگیری'];
function inqLines() {
  var out = [];
  (pcur.inquiries || []).forEach(function (it) {
    if (it.status === 'دریافت شده') {
      var ps = []; if (it.number) ps.push('شماره ' + fa(it.number)); if (it.date) ps.push('مورخه ' + fa(it.date));
      var au = String(it.authority || '').trim(); if (ps.length || au) out.push('بر اساس نامه ' + ps.join(' ') + (ps.length ? ' ' : '') + au);
    } else if (it.status) out.push('وضعیت استعلام ' + (it.authority || it.kind || '') + ': ' + it.status);
  });
  return out;
}
function inqUI() {
  var L = pcur.inquiries || [];
  return '<div class="dr" id="sec_inq"><b>استعلام‌ها و ملاحظات پرونده</b><p class="hint">استعلام‌های گرفته‌شده از دستگاه‌ها را ثبت کنید؛ متن آن‌ها در متغیر «ملاحظات» فرم‌ها و فایل Word می‌آید.</p>' +
    (L.length ? L.map(function (it, i) { return '<div class="it"><span><b>' + esc(it.kind || '') + '</b> ' + esc(it.authority || '') + ' · ' + esc(it.status || '') + (it.number ? ' · شماره ' + fa(esc(it.number)) : '') + (it.date ? ' · ' + fa(esc(it.date)) : '') + '</span><button class="b d" onclick="inqDel(' + i + ')">حذف</button></div>'; }).join('') : '<p class="hint">استعلامی ثبت نشده است.</p>') +
    '<div class="row"><div><label>نوع استعلام</label><select id="iqk">' + INQ_KINDS.map(function (x) { return '<option>' + x + '</option>'; }).join('') + '</select></div><div><label>وضعیت</label><select id="iqs">' + INQ_STATUS.map(function (x) { return '<option>' + x + '</option>'; }).join('') + '</select></div></div>' +
    '<div class="row"><div><label>مرجع / دستگاه پاسخ‌دهنده</label><input id="iqa" placeholder="مثلاً اداره منابع طبیعی شهرستان"></div><div><label>شماره نامه پاسخ</label><input id="iqn"></div></div>' +
    '<div class="row"><div><label>تاریخ نامه پاسخ</label><input id="iqd" data-dp="1" readonly placeholder="انتخاب تاریخ"></div><div></div></div>' +
    '<button class="b s" onclick="inqAdd()">+ افزودن استعلام</button>' +
    '<label>ملاحظات تکمیلی (به انتهای ملاحظات فرم‌ها اضافه می‌شود)</label><textarea id="pnotes">' + esc(pcur.notes || '') + '</textarea></div>';
}
function inqAdd() {
  pCap();
  var it = {kind: $('iqk').value, status: $('iqs').value, authority: $('iqa').value.trim(), number: en($('iqn').value).trim(), date: en($('iqd').value).trim()};
  if (it.status === 'دریافت شده' && (!it.number || !it.date) && !confirm('برای استعلام «دریافت شده» شماره و تاریخ نامه پاسخ وارد نشده است. ادامه می‌دهید؟')) return;
  (pcur.inquiries = pcur.inquiries || []).push(it); pRender();
}
function inqDel(i) { pCap(); pcur.inquiries.splice(i, 1); pRender(); }

/* ---------- نقشه و کروکی: تقریبی (استعلام) و دقیق، با پیش‌نمایش ---------- */
function v6CroqAttach(kind, a, points) {
  if (kind === 'approx') v6ApplyFill(a[0]);
  return fetch('/api/img', {method: 'POST', body: a[1]}).then(function (r) { return r.json(); }).then(function (img) {
    return (V6.fillP || Promise.resolve()).then(function () { V6.fillP = null; return v6api('croq/attach', {id: pcur.id, kind: kind, image_id: img.id, points: points || []}); });
  });
}
function v6CmMsg(t) { var e = $('v6cmmsg'); if (e) e.innerHTML = t || ''; }
function v6CmClose() { var e = $('v6cm'); if (e) e.remove(); var m = $('v6mapm'); if (m) m.remove(); }
function v6CroqModal(kind) {
  v6SaveQuiet().then(function (ok) {
    if (!ok) return;
    fetch('/api/v6/permit/info?id=' + pcur.id).then(function (r) { return r.json(); }).then(function (i) {
      if (i.errors) return v6err(i);
      V6.pinfo = i;
      if (!i.base_image && !i.base_vector) return alert('نقشه پایه هنوز بارگذاری نشده است (دسکتاپ: تنظیمات ← نقشه و کالیبراسیون).');
      if (!i.map_ready) return alert('نقشه کالیبره نشده است؛ ابتدا در تنظیمات نقشه حداقل ۳ نقطه‌ی کنترل ثبت و «بررسی و ذخیره کالیبراسیون» را بزنید.');
      v6CmClose();
      document.body.insertAdjacentHTML('beforeend', '<div class="v6-back" id="v6cm"><div class="v6-box"><h3>' + (kind === 'exact' ? 'کروکی دقیق ملک (پروانه)' : 'کروکی تقریبی ملک (استعلام – فرم ۱)') + '</h3><div id="v6cmmsg" class="hint"></div><div id="v6cmbody"></div></div></div>');
      if (kind === 'exact') v6CmExact(); else v6CmApprox();
    });
  });
}
function v6CmApprox() {
  var i = V6.pinfo; V6.pts = []; V6.zoom = .5;
  v6CmMsg('روی نقشه، چهار گوشه‌ی تقریبی ملک را به‌ترتیب (دور ملک) کلیک کنید. مختصات واقعی گوشه‌ها هم در فرم ثبت می‌شود.');
  $('v6cmbody').innerHTML = '<p class="hint">در حال آماده‌سازی نقشه…</p>';
  v6BaseSrc(i).then(function (b) {
    V6.k = b.k;
    $('v6cmbody').innerHTML = '<button class="b s" onclick="v6Zoom(1.25)">+</button><button class="b s" onclick="v6Zoom(.8)">−</button><button class="b s" onclick="v6PtsReset()">پاک کردن نقاط</button>' +
      '<div class="v6-map" id="v6mp"><div style="position:relative;display:inline-block" id="v6mw"><img id="v6mi" src="' + b.src + '"></div></div>' +
      '<button class="b" onclick="v6CmApproxPrev()">پیش‌نمایش کروکی</button><button class="b s" onclick="v6CmClose()">انصراف</button>';
    var im = $('v6mi'); im.onload = function () { v6Zoom(1); };
    im.onclick = function (e) {
      if (V6.pts.length >= 4) return;
      var r = im.getBoundingClientRect();
      V6.pts.push([(e.clientX - r.left) * im.naturalWidth / r.width, (e.clientY - r.top) * im.naturalHeight / r.height]); v6Dots();
    };
  }).catch(function () { v6CmMsg('نقشه بارگذاری نشد.'); });
}
function v6CmApproxPrev() {
  if (V6.pts.length !== 4) return alert('دقیقاً چهار گوشه را انتخاب کنید.');
  var pts = V6.pts.map(function (p) { return [p[0] * V6.k, p[1] * V6.k]; });     // پیکسل نمایش ← پیکسل مجازی/تصویر
  v6CroqRun('approx', pts).then(function (a) { v6CmPreview('approx', a, pts, v6CmApprox); }).catch(function () {});
}
function v6CmExact() {
  v6CmMsg('در حال ساخت کروکی از مختصات ثبت‌شده در فرم…');
  $('v6cmbody').innerHTML = '';
  v6api('croq/layout', {id: pcur.id, kind: 'exact'}).then(function (j) {
    if (!j.ok) {
      v6CmMsg('<b style="color:#b3382c">' + esc((j.errors || ['کروکی ساخته نشد.']).join(' ')) + '</b><br>اگر مختصات چهار گوشه‌ی ملک در فرم نیست، آن را از روی نقشه تعیین کنید.');
      $('v6cmbody').innerHTML = '<button class="b" onclick="v6PickCoords(function(){ return pull().then(function(){ v6CmExact(); }); })">انتخاب چهار گوشه‌ی ملک روی نقشه و پر کردن مختصات</button><button class="b s" onclick="v6CmClose()">بستن</button>';
      return;
    }
    v6CroqRun('exact').then(function (a) { v6CmPreview('exact', a, null, v6CmExact); }).catch(function () {});
  });
}
function v6CmPreview(kind, a, pts, back) {
  if (!a[1]) return alert('تبدیل کروکی به JPEG ناموفق بود.');
  V6.cmres = {kind: kind, a: a, pts: pts};
  var url = URL.createObjectURL(a[1]);
  v6CmMsg(kind === 'exact' ? 'کروکی دقیق از روی مختصات ثبت‌شده در فرم:' : 'پیش‌نمایش کروکی تقریبی (مختصات واقعی هم در فرم ثبت می‌شود):');
  $('v6cmbody').innerHTML = '<img src="' + url + '" style="max-width:100%;border:1px solid var(--bd);border-radius:8px;background:#fff"><div><button class="b" onclick="v6CmSave()">ثبت در پرونده</button>' +
    '<button class="b s" id="v6cmback">بازگشت</button>' + (kind === 'exact' ? '<button class="b s" onclick="v6PickCoords(function(){ return pull().then(function(){ v6CmExact(); }); })">اصلاح مختصات از روی نقشه</button>' : '') + '<button class="b s" onclick="v6CmClose()">بستن</button></div>';
  $('v6cmback').onclick = back;
}
function v6CmSave() {
  var r = V6.cmres; if (!r) return;
  v6CroqAttach(r.kind, r.a, r.pts).then(function (j) {
    if (!j.ok) return v6err(j);
    v6CmClose(); alert(r.kind === 'exact' ? 'کروکی دقیق در پرونده ثبت شد.' : 'کروکی تقریبی (فرم ۱) و مختصات گوشه‌ها در پرونده ثبت شد.');
    pull().then(function () { vPF(pcur.id); });
  });
}


/* ---------- نقشه‌ی پایه‌ی برداری (DXF/DWG): کشیدن هندسه روی canvas ---------- */
function v6VecLoad() {
  if (V6.vecP) return V6.vecP;
  V6.vecP = fetch('/api/v6/map/vector').then(function (r) { if (!r.ok) throw 0; return r.json(); }).catch(function () { V6.vecP = null; alert('نقشه برداری بارگذاری نشد.'); throw 0; });
  return V6.vecP;
}
function v6DrawVec(c, lay, vec) {
  var vs = vec.scale, ox = vec.origin[0], oy = vec.origin[1], s = lay.size[0] / lay.crop[2], W = lay.size[0], H = lay.size[1];
  var X = function (x) { return ((x - ox) * vs - lay.crop[0]) * s; }, Y = function (y) { return ((y - oy) * vs - lay.crop[1]) * s; };
  c.lineJoin = 'round'; c.lineWidth = Math.max(1.2, W / 1100);
  vec.groups.forEach(function (g) {
    c.beginPath(); c.strokeStyle = g.color || '#555';
    (g.paths || []).forEach(function (it) {
      var p = it.p || []; if (p.length < 2) return;
      var xs = [], ys = [], mnx = 1e18, mxx = -1e18, mny = 1e18, mxy = -1e18, i, xx, yy;
      for (i = 0; i < p.length; i++) { xx = X(p[i][0]); yy = Y(p[i][1]); xs.push(xx); ys.push(yy); if (xx < mnx) mnx = xx; if (xx > mxx) mxx = xx; if (yy < mny) mny = yy; if (yy > mxy) mxy = yy; }
      if (mxx < -20 || mnx > W + 20 || mxy < -20 || mny > H + 20) return;
      c.moveTo(xs[0], ys[0]); for (i = 1; i < xs.length; i++) c.lineTo(xs[i], ys[i]); if (it.c) c.closePath();
    });
    c.stroke();
  });
  var k = s / vs;
  (vec.texts || []).forEach(function (t) {
    var x = X(t.x), y = Y(t.y); if (x < -60 || x > W + 60 || y < -60 || y > H + 60) return;
    c.font = Math.max(11, Math.min(30, (t.h || 1.5) * k)) + 'px Vazirmatn,"B Nazanin",Tahoma'; c.fillStyle = t.color || '#333'; c.textAlign = 'left'; c.textBaseline = 'top'; c.fillText(String(t.t || ''), x, y);
  });
  c.textAlign = 'center'; c.textBaseline = 'middle';
}
/* تصویر نمایشی نقشه‌ی برداری برای کلیک‌کردن؛ k = پیکسل مجازی به ازای هر پیکسل نمایش */
function v6VecRaster(vec) {
  var W = vec.units[0], H = vec.units[1], ds = Math.min(3000 / W, 3000 / H), cv = document.createElement('canvas'), ox = vec.origin[0], oy = vec.origin[1];
  cv.width = Math.max(1, Math.round(W * ds)); cv.height = Math.max(1, Math.round(H * ds));
  var c = cv.getContext('2d'); c.fillStyle = '#fff'; c.fillRect(0, 0, cv.width, cv.height); c.lineWidth = 1; c.lineJoin = 'round';
  vec.groups.forEach(function (g) {
    c.beginPath(); c.strokeStyle = g.color || '#555';
    (g.paths || []).forEach(function (it) {
      var p = it.p || []; if (p.length < 2) return;
      c.moveTo((p[0][0] - ox) * ds, (p[0][1] - oy) * ds); for (var i = 1; i < p.length; i++) c.lineTo((p[i][0] - ox) * ds, (p[i][1] - oy) * ds); if (it.c) c.closePath();
    });
    c.stroke();
  });
  c.textBaseline = 'top';
  (vec.texts || []).forEach(function (t) { var px = Math.max(8, Math.min(16, (t.h || 1.5) * ds)); c.font = px + 'px Vazirmatn,"B Nazanin",Tahoma'; c.fillStyle = t.color || '#333'; c.fillText(String(t.t || ''), (t.x - ox) * ds, (t.y - oy) * ds); });
  return new Promise(function (res) { cv.toBlob(function (b) { res({src: URL.createObjectURL(b), k: vec.scale / ds}); }, 'image/jpeg', .85); });
}
function v6BaseSrc(i) {
  if (i.base_image) return Promise.resolve({src: '/api/img?id=' + i.base_image, k: 1});
  return v6VecLoad().then(v6VecRaster);
}


/* ---------- فیش حقوقی و پرسنل ---------- */
function v6PaySlips() {
  var m = v6PayMonth();
  window.open('/api/v6/payroll/slips?month=' + encodeURIComponent(m), '_blank');
}
function v6PaySlipsTpl() {
  var m = v6PayMonth();
  window.open('/api/v6/payroll/slips?fmt=docx&month=' + encodeURIComponent(m), '_blank');
}
function v6Personnel() {
  v6List('PS');
  $('v').insertAdjacentHTML('afterbegin', '<div class="card"><b>ورود پرسنل از Excel</b><p class="hint">ابتدا فایل نمونه را بگیرید، ردیف‌ها را با اطلاعات پرسنل جایگزین کنید و همان فایل را وارد کنید. ردیف‌های تکراری (کد ملی موجود) نادیده گرفته می‌شوند.</p>' +
    '<button class="b s" onclick="location.href=\'/api/v6/personnel/sample\'">دریافت فایل نمونه (Excel)</button><button class="b s" onclick="$(\'v6psimp\').click()">ورود از فایل Excel</button><input type="file" id="v6psimp" class="hide" accept=".xlsx" onchange="v6PersImport(this)"></div>');
}
function v6PersImport(inp) {
  var f = inp.files[0]; if (!f) return;
  f.arrayBuffer().then(function (buf) {
    var u = new Uint8Array(buf), s = ''; for (var i = 0; i < u.length; i += 8192) s += String.fromCharCode.apply(null, u.subarray(i, i + 8192));
    return v6api('personnel/import', {b64: btoa(s)});
  }).then(function (j) {
    inp.value = ''; if (!j.ok) return v6err(j);
    alert(fa(j.added) + ' نفر اضافه شد.' + (j.messages.length ? '\n\n' + j.messages.slice(0, 12).join('\n') + (j.messages.length > 12 ? '\n…' : '') : ''));
    pull().then(function () { render(); });
  });
}
