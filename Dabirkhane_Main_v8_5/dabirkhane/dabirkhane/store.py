"""ذخیره‌سازی SQLite، ادغام تغییرات هم‌زمان و فیلتر داده بر اساس نقش."""
import json, os, sqlite3, threading, time, secrets, hmac
from datetime import datetime
from .config import DATA, BKDIR, LISTS
import json as _json
from .constants import COUNCIL_LISTS, DEHYAR_ONLY, TAB_LISTS, clean_perms
from .security import hash_pw

UNSET = object()


def _perms_dump(role, perms):
    if role != 'clerk' or perms is None:
        return None
    return _json.dumps(clean_perms(perms), ensure_ascii=False)


def _perms_load(role, raw):
    if role != 'clerk' or not raw:
        return None
    try:
        return clean_perms(_json.loads(raw))
    except ValueError:
        return None


class Store:
    def __init__(self):
        self.lock = threading.RLock()
        self.con = sqlite3.connect(os.path.join(DATA, 'dabirkhane.db'), check_same_thread=False)
        # نسخه ۸٫۲ (بازخورد ۵ — بهینه‌سازی مصرف RAM و پایگاه‌داده):
        # WAL = کمتر شدن شلوغی journal و برخورد هم‌زمان؛ cache کوچک‌تر = مصرف RAM کمتر؛
        # NORMAL = سریع‌تر با حفظ ایمنی در کنار WAL.
        try:
            self.con.execute('pragma journal_mode=WAL')
            self.con.execute('pragma synchronous=NORMAL')
            self.con.execute('pragma cache_size=-2000')       # ≈۲ مگابایت کش صفحه‌ها (پیش‌فرض بسیار بزرگ‌تر بود)
            self.con.execute('pragma temp_store=MEMORY')
            # نسخه ۸٫۵ (بازخورد ۲): منتظر نشدن بی‌پایان روی قفل پایگاه‌داده + mmap خواندن سریع‌تر صفحه‌ها
            self.con.execute('pragma busy_timeout=5000')
            self.con.execute('pragma mmap_size=268435456')
        except sqlite3.Error:
            pass
        self.con.execute('create table if not exists kv(k text primary key, v text, rev integer)')
        self.con.execute('create table if not exists users(id integer primary key autoincrement, username text unique, name text, role text, salt text, hash text)')
        self.con.execute('create table if not exists sessions(token text primary key, uid integer, exp real)')
        if 'perms' not in [r[1] for r in self.con.execute('pragma table_info(users)')]:
            self.con.execute('alter table users add column perms text')   # دسترسی سفارشی کاربر (JSON)
        self.con.commit()
        # ---- نسخه ۲ پایگاه‌داده (بازخورد ۳ نسخه ۸٫۵): هر رکورد = یک سطر با ایندکس به‌جای یک
        # بلوک JSON عظیم. مهاجرت فقط با کلید «مهاجرت پایگاه داده» در تنظیمات انجام می‌شود؛
        # تا قبل از آن همین کلاس مثل نسخه‌های قبل با سطر kv کار می‌کند.
        self._v2 = False
        try:
            tables = [r[0] for r in self.con.execute("select name from sqlite_master where type='table'")]
            uv = self.con.execute('pragma user_version').fetchone()[0]
            if 'rec' in tables and int(uv) >= 2 and self._row() is None:
                self._v2 = True
        except sqlite3.Error:
            self._v2 = False
        # نسخه ۸٫۲ (بازخورد ۵): به‌جای کش آبجکتِ مشترک (خطر تغییر هم‌زمان بین چند Repo)،
        # فقط «get_if_changed» فراهم می‌شود تا pull وقتی rev عوض نشده، کل JSON دوباره parse نکند.

    def _row(self):
        return self.con.execute("select v, rev from kv where k='db'").fetchone()

    # ------------------------------------------------ ساختار نسخه ۲ (بازخورد ۳ نسخه ۸٫۵)
    def _kv_get(self, key):
        r = self.con.execute('select v from kv where k=?', (key,)).fetchone()
        return r[0] if r else None

    def _v2_rev(self):
        try:
            return int(float(self._kv_get('rev') or 0))
        except (ValueError, TypeError):
            return 0

    @staticmethod
    def _split(db):
        """کلیدهای فهرست‌وار (فهرست دیکشنری‌ها) از بقیه (cfg، tomb، ...) جدا می‌کند."""
        lists = {k: v for k, v in (db or {}).items() if isinstance(v, list) and (not v or isinstance(v[0], dict))}
        rest = {k: v for k, v in (db or {}).items() if k not in lists}
        return lists, rest

    def _v2_read(self):
        """سرهم‌بندی db از سطرهای rec (به ترتیب seq) + کلیدهای غیرفهرستی از kv."""
        db = {}
        for lst, v in self.con.execute('select list, v from rec order by list, seq'):
            db.setdefault(lst, []).append(json.loads(v))
        for k in json.loads(self._kv_get('listkeys') or '[]'):
            db.setdefault(k, [])
        meta = self._kv_get('meta_db')
        if meta:
            try:
                db.update(json.loads(meta))
            except ValueError:
                pass
        return db

    def _v2_write(self, db, only=None):
        """نوشتن فهرست‌ها در جدول rec (فقط کلیدهای only اگر داده شده باشد؛ در غیر این‌صورت همه)؛
        کلیدهای غیرفهرستی همیشه کامل در kv بازنویسی می‌شوند. سطرهای بدون تغییر دست‌نخورده می‌مانند
        تا نوشتن هر ذخیره فقط به اندازه‌ی تغییرات واقعی باشد."""
        targets = db if only is None else {k: (db.get(k) or []) for k in (only or ())}
        lists, _ = self._split(targets)
        lk = json.loads(self._kv_get('listkeys') or '[]') if self._kv_get('listkeys') else []
        listkeys = set(lk) | set(lists.keys())
        _, rest = self._split(db)
        self.con.execute('insert or replace into kv(k,v,rev) values(?,?,NULL)',
                         ('meta_db', json.dumps(rest, ensure_ascii=False, separators=(',', ':'))))
        self.con.execute('insert or replace into kv(k,v,rev) values(?,?,NULL)',
                         ('listkeys', json.dumps(sorted(listkeys), ensure_ascii=False)))
        for lst, rows in lists.items():
            old = {r[0]: (r[1], r[2]) for r in self.con.execute('select rid, seq, v from rec where list=?', (lst,))}
            new = {}
            for seq, x in enumerate(rows):
                rid = x.get('id') if isinstance(x, dict) else None
                rid = str(rid) if rid is not None else '_i%d' % seq
                new[str(rid)] = (seq, json.dumps(x, ensure_ascii=False, separators=(',', ':')))
            gone = [(lst, r) for r in old if r not in new]
            touched = [(lst, rid, sq, sv) for rid, (sq, sv) in new.items() if old.get(rid) != (sq, sv)]
            if gone:
                self.con.executemany('delete from rec where list=? and rid=?', gone)
            if touched:
                self.con.executemany('insert or replace into rec(list,rid,seq,v) values(?,?,?,?)', touched)

    def get(self):
        with self.lock:
            if self._v2:
                return (self._v2_read(), self._v2_rev())
            r = self._row()
            return (json.loads(r[0]), r[1]) if r else (None, 0)

    def get_if_changed(self, rev):
        """اگر ویرایش جدیدی ذخیره نشده باشد (None, rev) برمی‌گرداند تا pull کل JSON دوباره parse نکند
        (نسخه ۸٫۲ — بازخورد ۵: کاهش مصرف RAM/CPU در هر تعویض صفحه و هر tick)."""
        with self.lock:
            if self._v2:
                crev = self._v2_rev()
                if crev == rev:
                    return (None, crev)
                return (self._v2_read(), crev)
            r = self._row()
            if r is None:
                return (None, 0)
            crev = r[1]
            if crev == rev:
                return (None, crev)
            return (json.loads(r[0]), crev)

    def put(self, rev, inc, dirty=None):
        with self.lock:
            if self._v2:
                crev = self._v2_rev()
                merged = None
                if rev != crev:
                    inc = merge(self._v2_read(), inc)
                    merged = inc
                nrev = crev + 1
                if merged is not None or dirty is None:
                    self._v2_write(inc)
                else:
                    self._v2_write(inc, only=set(dirty) | {'AU'})   # AU همیشه همراه تغییرات نوشته می‌شود
                self.con.execute("insert or replace into kv(k,v,rev) values('rev',?,?)", (str(nrev), nrev))
                self.con.commit()
                self._backup(inc)
                return nrev, merged
            r = self._row()
            cur, crev = (json.loads(r[0]), r[1]) if r else (None, 0)
            merged = None
            if cur is not None and rev != crev:
                inc = merge(cur, inc)
                merged = inc
            nrev = crev + 1
            self.con.execute("insert or replace into kv(k,v,rev) values('db',?,?)",
                             (json.dumps(inc, ensure_ascii=False), nrev))
            self.con.commit()
            self._backup(inc)
            return nrev, merged

    def replace(self, db):
        with self.lock:
            if self._v2:
                self._v2_write(db)
                nrev = self._v2_rev() + 1
                self.con.execute("insert or replace into kv(k,v,rev) values('rev',?,?)", (str(nrev), nrev))
                self.con.commit()
                return
            r = self._row()
            nrev = (r[1] if r else 0) + 1
            self.con.execute("insert or replace into kv(k,v,rev) values('db',?,?)",
                             (json.dumps(db, ensure_ascii=False), nrev))
            self.con.commit()

    def users_count(self):
        with self.lock:
            return self.con.execute('select count(*) from users').fetchone()[0]

    def add_user(self, username, name, role, pw, perms=None):
        salt, h = hash_pw(pw)
        with self.lock:
            self.con.execute('insert into users(username,name,role,salt,hash,perms) values(?,?,?,?,?,?)',
                             (username, name, role, salt, h, _perms_dump(role, perms)))
            self.con.commit()
            return self.con.execute('select id from users where username=?', (username,)).fetchone()[0]

    def check_login(self, username, pw):
        with self.lock:
            r = self.con.execute('select id,name,role,salt,hash,perms from users where username=?', (username,)).fetchone()
        if r and hmac.compare_digest(hash_pw(pw, r[3])[1], r[4]):
            return {'id': r[0], 'name': r[1], 'role': r[2], 'username': username, 'perms': _perms_load(r[2], r[5])}
        return None

    def list_users(self):
        with self.lock:
            return [{'id': a, 'username': b, 'name': c, 'role': d, 'perms': _perms_load(d, e)} for a, b, c, d, e in
                    self.con.execute('select id,username,name,role,perms from users order by id')]

    def update_user(self, uid, name=None, role=None, pw=None, username=None, perms=UNSET):
        with self.lock:
            if perms is not UNSET or role:
                cur_role = role or self.con.execute('select role from users where id=?', (uid,)).fetchone()[0]
                if perms is UNSET:
                    old = self.con.execute('select perms from users where id=?', (uid,)).fetchone()[0]
                    perms = _perms_load(cur_role, old)
                self.con.execute('update users set perms=? where id=?', (_perms_dump(cur_role, perms), uid))
            if name:
                self.con.execute('update users set name=? where id=?', (name, uid))
            if role:
                self.con.execute('update users set role=? where id=?', (role, uid))
            if username:
                self.con.execute('update users set username=? where id=?', (username, uid))
            if pw:
                salt, h = hash_pw(pw)
                self.con.execute('update users set salt=?, hash=? where id=?', (salt, h, uid))
                self.con.execute('delete from sessions where uid=?', (uid,))
            self.con.commit()

    def delete_user(self, uid):
        with self.lock:
            self.con.execute('delete from users where id=?', (uid,))
            self.con.execute('delete from sessions where uid=?', (uid,))
            self.con.commit()

    def reset_password(self, username, pw):
        with self.lock:
            r = self.con.execute('select id from users where username=?', (username,)).fetchone()
        if not r:
            return False
        self.update_user(r[0], pw=pw)
        return True

    def new_session(self, uid):
        t = secrets.token_hex(32)
        with self.lock:
            self.con.execute('insert into sessions(token,uid,exp) values(?,?,?)', (t, uid, time.time() + 30 * 86400))
            self.con.commit()
        return t

    def session_user(self, token):
        if not token:
            return None
        with self.lock:
            r = self.con.execute('select u.id,u.name,u.role,u.username,s.exp,u.perms from sessions s join users u on u.id=s.uid where s.token=?', (token,)).fetchone()
            if not r or r[4] < time.time():
                return None
            if r[4] - time.time() < 29 * 86400:
                self.con.execute('update sessions set exp=? where token=?', (time.time() + 30 * 86400, token))
                self.con.commit()
        return {'id': r[0], 'name': r[1], 'role': r[2], 'username': r[3], 'perms': _perms_load(r[2], r[5])}

    def drop_session(self, token):
        with self.lock:
            self.con.execute('delete from sessions where token=?', (token,))
            self.con.commit()

    def put_role(self, role, rev, inc, perms=None, dirty=None):
        with self.lock:
            if self._v2:
                crev = self._v2_rev()
                merged = None
                cur = None
                if role != 'dehyar' or rev != crev:
                    cur = self._v2_read()
                if cur is not None and rev != crev:
                    inc = merge(cur, inc)
                    merged = inc
                if role == 'clerk':
                    # کاربر دهیاری این بخش‌ها را نمی‌بیند و نباید بتواند آن‌ها را تغییر دهد یا پاک کند
                    for k in hidden_lists(perms):
                        inc[k] = (cur or {}).get(k, [])
                    _union(inc, cur or {}, 'AU')
                elif role == 'council':
                    inc = self._council_merge(cur or {}, inc)
                nrev = crev + 1
                if merged is not None or dirty is None:
                    self._v2_write(inc)
                else:
                    self._v2_write(inc, only=set(dirty) | {'AU'})
                self.con.execute("insert or replace into kv(k,v,rev) values('rev',?,?)", (str(nrev), nrev))
                self.con.commit()
                self._backup(inc)
                return nrev, merged
            r = self._row()
            cur, crev = (json.loads(r[0]), r[1]) if r else (None, 0)
            if cur is None or role == 'dehyar':
                return self.put(rev, inc, dirty=dirty)
            if role == 'clerk':
                # کاربر دهیاری این بخش‌ها را نمی‌بیند و نباید بتواند آن‌ها را تغییر دهد یا پاک کند
                for k in hidden_lists(perms):
                    inc[k] = cur.get(k, [])
                _union(inc, cur, 'AU')
                return self.put(rev, inc, dirty=dirty)
            new = self._council_merge(cur, inc)
            nrev = crev + 1
            self.con.execute("insert or replace into kv(k,v,rev) values('db',?,?)", (json.dumps(new, ensure_ascii=False), nrev))
            self.con.commit()
            return nrev, new

    def _council_merge(self, cur, inc):
        """ادغام سمتِ سرور برای نقش شورا (از put_role نسخه‌های قبل جدا شد تا در هر دو ساختار مشترک باشد)."""
        new = dict(cur)
        tomb = set(cur.get('tomb', [])) | set(inc.get('tomb', []))
        for k in ('S', 'R', 'T', 'A', 'AM'):
            m = {x.get('id'): x for x in cur.get(k, [])}
            for x in inc.get(k, []):
                m[x.get('id')] = x
            new[k] = [x for i, x in m.items() if i not in tomb]
        _union(new, cur, 'AU', inc)
        cn = ((new.get('cfg') or {}).get('cn') or {})
        icn = ((inc.get('cfg') or {}).get('cn') or {})
        if cn.get('yr') == icn.get('yr'):
            for k in ('in', 'out', 'pr', 'rq', 'pc', 'pf'):      # اصلاح PM-5: شمارندهٔ pf هم ادغام می‌شود
                cn[k] = max(cn.get(k, 0), icn.get(k, 0))
        new['tomb'] = sorted(tomb, key=str)[-3000:]
        return new

    def migrate_to_v2(self):
        """مهاجرت یک‌طرفه از پایگاه نسخه ۱ (سطر JSON کل داده) به نسخه ۲ (سطر per رکورد + ایندکس) —
        کلید یک‌بارمصرف در تنظیمات (بازخورد ۳ نسخه ۸٫۵).
        داخل یک تراکنش انجام می‌شود؛ اگر راستی‌آزمایی (برابر بودن کل داده بازسرهم‌شده با داده اصلی)
        شکست بخورد rollback می‌شود و پایگاه قدیمی دست‌نخورده می‌ماند. پیش از شروع، یک پشتیبان JSON
        کامل در data/backup ذخیره می‌شود. پس از موفقیت، سطر قدیمی 'db' حذف می‌شود (حذف پایگاه قدیمی)."""
        with self.lock:
            if self._v2:
                return True, 'پایگاه داده از قبل در ساختار جدید است.'
            r = self._row()
            db = json.loads(r[0]) if r and r[0] else None
            if db is None:
                return False, 'داده‌ای برای مهاجرت پیدا نشد (برنامه را یک بار باز و بسته کنید).'
            bfn = ''
            try:
                os.makedirs(BKDIR, exist_ok=True)
                bfn = os.path.join(BKDIR, 'before-db-migration-%s.json' % datetime.now().strftime('%Y%m%d-%H%M%S'))
                with open(bfn, 'w', encoding='utf-8') as f:
                    json.dump(db, f, ensure_ascii=False)
            except OSError:
                bfn = ''
            try:
                self.con.execute('create table if not exists rec(list text, rid text, seq integer, v text, primary key(list, rid))')
                self.con.execute('create index if not exists idx_rec_list on rec(list, seq)')
                self.con.execute('delete from rec')
                self._v2_write(db)
                nrev = (r[1] if r else 0)      # محتوای داده عوض نشده؛ rev هم حفظ می‌شود تا کلاینت‌ها بی‌دلیل pull نکنند
                self.con.execute("insert or replace into kv(k,v,rev) values('rev',?,?)", (str(nrev), nrev))
                check = self._v2_read()
                if check != db:
                    self.con.rollback()
                    return False, 'راستی‌آزمایی مهاجرت ناموفق بود؛ پایگاه قدیمی بدون تغییر ماند.'
                self.con.execute("delete from kv where k='db'")   # حذف پایگاه قدیمی
                self.con.execute('pragma user_version=2')
                self.con.commit()
                self._v2 = True
                try:
                    from .domain import log as LOG
                    LOG.event(check, 'info', 'پایگاه داده به ساختار جدید (نسخه ۲) منتقل شد؛ سطر قدیمی JSON حذف شد.', where='store.migrate_to_v2')
                    self._v2_write(check, only={'LOG'})
                    self.con.commit()
                except Exception:
                    pass
                msg = 'مهاجرت انجام شد.' + (' پشتیبان JSON: %s' % bfn if bfn else '')
                return True, msg
            except Exception as e:  # noqa: BLE001
                try:
                    self.con.rollback()
                except Exception:
                    pass
                return False, 'مهاجرت ناموفق بود: %s' % e

    def _backup(self, db):
        fn = os.path.join(BKDIR, 'db-%s.json' % datetime.now().strftime('%Y%m%d'))
        if not os.path.exists(fn):
            with open(fn, 'w', encoding='utf-8') as f:
                json.dump(db, f, ensure_ascii=False)
            files = sorted(x for x in os.listdir(BKDIR) if x.startswith('db-'))
            for old in files[:-30]:
                try: os.remove(os.path.join(BKDIR, old))
                except OSError: pass

def _deep_merge(base, over):
    """ادغام عمیق دو دیکشنری؛ مقدارهای over اولویت دارند (اصلاح FN-4)."""
    out = dict(base)
    for k, v in (over or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _deep_merge(out[k], v)
        else:
            out[k] = v
    return out


def merge(cur, inc):
    tomb = set(cur.get('tomb', [])) | set(inc.get('tomb', []))
    out = dict(inc)
    for k in LISTS:
        m = {x.get('id'): x for x in cur.get(k, [])}
        for x in inc.get(k, []):
            m[x.get('id')] = x
        out[k] = [x for i, x in m.items() if i not in tomb]
    cc = (cur.get('cfg') or {}).get('cn', {})
    ic = (out.get('cfg') or {}).get('cn', {})
    if out.get('cfg') is not None:
        if cc.get('yr') == ic.get('yr'):
            for k in ('in', 'out', 'pr', 'rq', 'pc', 'pf'):      # اصلاح PM-5: pf هم ادغام می‌شود
                ic[k] = max(ic.get(k, 0), cc.get(k, 0))
        elif (cc.get('yr') or 0) > (ic.get('yr') or 0):
            out['cfg']['cn'] = cc
        # اصلاح FN-4: بقیهٔ کلیدهای تنظیمات کل‌به‌کل ادغام می‌شوند تا تنظیماتِ هم‌زمانِ دو کاربر
        # (مثل مقادیر سالانهٔ حقوق، حساب‌های بانکی، پیام‌رسان‌ها) یکدیگر را پاک نکنند.
        cs_all = cur.get('cfg') or {}
        is_all = out.get('cfg') or {}
        for k in cs_all:
            if k in ('cn', 'seq', 'payroll_year', 'social'):
                continue                                   # این‌ها پایین با قاعدهٔ خودشان ادغام می‌شوند
            if k not in is_all:
                is_all[k] = cs_all[k]
            elif isinstance(cs_all[k], dict) and isinstance(is_all[k], dict):
                is_all[k] = _deep_merge(cs_all[k], is_all[k])
        # مقادیر سالانهٔ حقوق به تفکیک سال ادغام می‌شوند (ویرایش سال‌های متفاوت هم‌زمان از بین نمی‌رود)
        py_c = cs_all.get('payroll_year') or {}
        py_i = is_all.setdefault('payroll_year', {})
        for y, v in py_c.items():
            py_i[y] = _deep_merge(v, py_i.get(y) or {})
        # تنظیمات پیام‌رسان‌ها هم عمیق ادغام می‌شود (توکن/پروکسی‌های ثبت‌شده پاک نمی‌شوند)
        sc = cs_all.get('social') or {}
        is_all['social'] = _deep_merge(sc, is_all.get('social') or {})
    cs, is_ = (cur.get('cfg') or {}).get('seq') or {}, (out.get('cfg') or {}).get('seq')
    if is_ is not None:
        for k, c in cs.items():
            o = is_.setdefault(k, dict(c))
            if o.get('yr') == c.get('yr'):
                o['n'] = max(o.get('n', 0), c.get('n', 0))
            elif (c.get('yr') or 0) > (o.get('yr') or 0):
                is_[k] = dict(c)
    if len(out.get('AU') or []) > 5000:
        out['AU'] = out['AU'][-5000:]
    out['tomb'] = sorted(tomb, key=str)[-3000:]
    return out


def _union(target, cur, key, inc=None):
    """فهرست سوابق (AU) را با ادغام بر اساس شناسه نگه می‌دارد تا ثبت یک کاربر دیگری را پاک نکند."""
    mine = (inc if inc is not None else target).get(key, [])
    m = {x.get('id'): x for x in cur.get(key, [])}
    for x in mine:
        m[x.get('id')] = x
    target[key] = list(m.values())[-5000:]


SAFE_CFG = ('org', 'sub', 'council', 'head', 'name', 'font', 'fs', 'sz', 'cw', 'ch', 'lh', 'cn', 'pre', 'village',
            'bakhsh', 'shahrestan', 'bakhshdari', 'province', 'pfont', 'pfs', 'members', 'dtm', 'minutesTpl')

def hidden_lists(perms=None):
    """فهرست‌هایی که کاربر دهیاری نمی‌بیند (مگر دهیار بخش مربوط را برایش مجاز کرده باشد)."""
    granted = set()
    for tab in (perms or []):
        granted.update(TAB_LISTS.get(tab, ()))
    return [k for k in COUNCIL_LISTS + DEHYAR_ONLY if k not in granted]


# اصلاح SM-5: کلیدهای رمزی تنظیمات که فقط دهیار (مدیر) حق دیدن/ویرایش دارد
SECRET_CFG_KEYS = ('social', 'sms', 'gist', 'bank_dehyari', 'bank_council')


def sanitize_for_role(db, role):
    """برای نقش غیرمدیر، تنظیمات رمزی (توکن پیام‌رسان‌ها، پیامک، gist) بی‌مقدار می‌شود
    تا توکن کانال رسمی در دسترس نقش‌های دیگر یا خروجی وب نباشد. کپی است."""
    if role == 'dehyar' or not isinstance(db, dict):
        return db
    out = dict(db)
    cfg = dict(out.get('cfg') or {})
    for k in SECRET_CFG_KEYS:
        if k in cfg:
            cfg[k] = {}
    out['cfg'] = cfg
    return out


def filter_for(role, db, perms=None):
    if db is None or role == 'dehyar':
        return db
    out = dict(db)
    if role == 'clerk':
        for k in hidden_lists(perms):
            out[k] = []
        out['AU'] = []
        return out
    cfg = db.get('cfg') or {}
    return {'S': db.get('S', []), 'R': db.get('R', []), 'L': [], 'P': [], 'E': [], 'H': [],
            'tpl': [t for t in db.get('tpl', []) if t.get('cat') == 'minutes'],
            'dt': [t for t in db.get('dt', []) if t.get('cat') == 'minutes'],
            'T': db.get('T', []), 'A': db.get('A', []), 'AM': db.get('AM', []),
            'cfg': {k: cfg[k] for k in SAFE_CFG if k in cfg}, 'tomb': db.get('tomb', []), 'seedP': db.get('seedP'), 'seedM': db.get('seedM')}

