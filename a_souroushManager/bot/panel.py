"""پنل وب مدیریت؛ داخل همان پردازش ربات اجرا می‌شود تا رم جدا مصرف نکند."""
import hmac, os, secrets, time
from html import escape
from urllib.parse import quote

from aiohttp import web
from .guide import HELP

PASSWORD_FILE = 'panel.txt'
# تم: سطح‌های خنثی روشن، یک لهجهٔ سبزآبی، بدون گرادیان و سایهٔ رنگی
STYLE = '''*{box-sizing:border-box}
body{font-family:'Vazirmatn',Tahoma,sans-serif;margin:0;background:#f4f4f1;color:#1d2129}
main{max-width:1100px;margin:0 auto;padding:24px 16px 40px}
h1{font-size:22px;font-weight:600;margin:0}
h2{font-size:17px;font-weight:600;margin:0 0 8px}
p{margin:4px 0 12px;line-height:1.9}
small{color:#68707d}
.head{display:flex;justify-content:space-between;align-items:flex-start;gap:16px;margin-bottom:16px}
.head nav{display:flex;gap:8px;align-items:center}
.muted{color:#68707d;margin:4px 0 0}
.card{background:#fff;border:1px solid #e2e2db;border-radius:16px;padding:20px 24px;margin-bottom:16px}
.stats{display:flex;flex-wrap:wrap;gap:16px 40px}
.stats div{min-width:96px}
.stats b{display:block;font-size:24px;font-weight:600;font-variant-numeric:tabular-nums}
.stats span{color:#68707d;font-size:13px}
.msg{background:#eef6f5;border:1px solid #cfe3e0;border-radius:8px;padding:8px 12px}
table{width:100%;border-collapse:collapse}
th{color:#68707d;font-weight:400;font-size:13px;text-align:right;padding:8px 12px;border-bottom:1px solid #e2e2db}
td{padding:12px;border-bottom:1px solid #eeeDE8;vertical-align:top;line-height:1.8}
td:not(:last-child){white-space:nowrap}
td:last-child{min-width:360px}
tr:last-child td{border-bottom:0}
.dot{display:inline-block;width:8px;height:8px;border-radius:50%;background:#9aa1ab;margin-left:6px}
.dot.on{background:#0f766e}
.scroll{overflow-x:auto}
input,button,textarea{font:inherit}
input,textarea{border:1px solid #cfcfc8;border-radius:8px;padding:8px 12px;background:#fff;color:#1d2129}
input[type=number]{width:88px}
input[type=text]{min-width:260px}
textarea{width:100%;box-sizing:border-box;resize:vertical}
button,.btn{display:inline-block;border:1px solid #0f766e;background:#0f766e;color:#fff;border-radius:8px;padding:8px 16px;cursor:pointer;text-decoration:none}
button.ghost,.btn.ghost{background:#fff;color:#1d2129;border-color:#cfcfc8}
button.danger{background:#fff;color:#b42318;border-color:#e3b3ae}
button:disabled{opacity:.55;cursor:default}
:focus-visible{outline:2px solid #0f766e;outline-offset:2px}
form{display:inline-flex;gap:8px;align-items:center;margin:2px;flex-wrap:wrap}
form.block{display:flex;flex-direction:column;align-items:stretch}
form.block button{align-self:flex-end}
.bar{height:8px;background:#e7e7e0;border-radius:8px;overflow:hidden;margin:12px 0 8px}
.bar i{display:block;height:100%;width:0;background:#0f766e}
.counts{display:flex;flex-wrap:wrap;gap:8px 24px;color:#68707d;font-variant-numeric:tabular-nums}
.counts b{color:#1d2129}
#berrors{white-space:pre-wrap;color:#b42318;margin:8px 0 0}
.login{max-width:360px;margin:64px auto}
.login form{display:flex;flex-direction:column;align-items:stretch}
code{background:#f0efeb;border-radius:8px;padding:2px 8px;font-family:inherit}
.cmd{display:flex;justify-content:space-between;gap:16px;padding:8px 0;border-bottom:1px solid #eeeDE8;flex-wrap:wrap}
.cmd:last-child{border-bottom:0}
.cmd p{margin:0;color:#3d4450;white-space:pre-wrap}
.kv{display:flex;justify-content:space-between;gap:16px;padding:8px 0;border-bottom:1px solid #eeeDE8}
.kv:last-child{border-bottom:0}
.kv span{color:#68707d}
.kv b{font-variant-numeric:tabular-nums;font-weight:500;text-align:left}
.wordrow{border-bottom:1px solid #eeeDE8;padding:8px 0}
.wordrow summary{cursor:pointer;padding:4px 0}
.wordrow .answers{white-space:pre-wrap;background:#f6f6f3;border-radius:8px;padding:8px 12px}
.cred{display:flex;gap:8px;align-items:center;margin:8px 0}
.cred span{min-width:120px;color:#68707d}
.cred input{flex:1;min-width:0}
.toggles{display:flex;flex-wrap:wrap;gap:8px 20px;margin:8px 0 16px}
.toggles label{display:inline-flex;gap:6px;align-items:center;cursor:pointer}
.banner-img{max-width:100%;max-height:240px;border-radius:8px;border:1px solid #e2e2db}
.chips{display:flex;flex-wrap:wrap;gap:8px;margin-top:8px}
.chip{display:inline-flex;gap:8px;align-items:center;border:1px solid #e2e2db;border-radius:999px;padding:4px 4px 4px 12px}
.chip button{padding:2px 10px;border-radius:999px}
@media (max-width:640px){main{padding:16px 8px 32px}.card{padding:16px}td:last-child{min-width:280px}input[type=text]{min-width:200px}}'''

BROADCAST_SECTION = '''<section class="card"><h2>پیام همگانی</h2>
<p>پیام به همه گروه‌های روشن ارسال می‌شود و نتیجه هر گروه زنده همین‌جا نشان داده می‌شود</p>
<form class="block" id="bform" method="post" action="/broadcast">
<textarea name="text" rows="4" maxlength="4000" required aria-label="متن پیام"></textarea>
<div><button id="bbtn" type="submit">ارسال به همه گروه‌ها</button></div></form>
<div id="bwrap" hidden>
<div class="bar"><i id="bfill"></i></div>
<div class="counts"><span>کل گروه‌های روشن: <b id="btotal">0</b></span><span>موفق: <b id="bsent">0</b></span><span>ناموفق: <b id="bfailed">0</b></span><span id="bcurrent"></span></div>
<p id="berrors"></p></div></section>
<script>
var bform=document.getElementById('bform');
function bshow(s){
document.getElementById('bwrap').hidden=false;
var total=s.total||0,done=(s.sent||0)+(s.failed||0);
document.getElementById('bfill').style.width=(total?Math.round(done/total*100):0)+'%';
document.getElementById('btotal').textContent=total;
document.getElementById('bsent').textContent=s.sent||0;
document.getElementById('bfailed').textContent=s.failed||0;
document.getElementById('bcurrent').textContent=s.running?('در حال ارسال به '+s.current):(s.done?'ارسال تمام شد':'');
document.getElementById('berrors').textContent=(s.errors||[]).map(function(e){return e.name+' ('+e.id+'): '+e.error;}).join('\\n');
}
bform.onsubmit=async function(ev){
ev.preventDefault();
var btn=document.getElementById('bbtn');btn.disabled=true;
var r=await fetch('/broadcast',{method:'POST',body:new FormData(bform)});
var s=await r.json().catch(function(){return {};});
if(!r.ok){document.getElementById('bwrap').hidden=false;document.getElementById('berrors').textContent=s.error||'ارسال شروع نشد';btn.disabled=false;return;}
bshow(s);
while(s.running){await new Promise(function(res){setTimeout(res,1000);});s=await (await fetch('/broadcast/status')).json();bshow(s);}
btn.disabled=false;
};
</script>'''

# راهنما فقط از روی دستورهای واقعی ربات (بخش راهنمای خود ربات و REPORT.md) نوشته شده است


def load_password(configured):
    if configured:return configured
    if os.path.exists(PASSWORD_FILE):
        with open(PASSWORD_FILE) as f:saved = f.read().strip()
        if saved:return saved
    password = secrets.token_urlsafe(12)
    with os.fdopen(os.open(PASSWORD_FILE,os.O_WRONLY | os.O_CREAT | os.O_TRUNC,0o600),'w') as f:f.write(password)
    return password


def page(body):
    return web.Response(content_type='text/html',headers={'Cache-Control':'no-store','X-Frame-Options':'DENY','Referrer-Policy':'no-referrer'},text=
        f'<!doctype html><html lang="fa" dir="rtl"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><meta name="color-scheme" content="light">'
        f'<link rel="stylesheet" href="https://cdn.jsdelivr.net/gh/rastikerdar/vazirmatn@v33.003/Vazirmatn-font-face.css">'
        f'<title>پنل ربات</title><style>{STYLE}</style><main>{body}</main></html>')


def help_page():
    parts = ['<div class="head"><div><h1>راهنمای ربات آرنو</h1><p class="muted">دسته‌بندی دستورها با مثال برای ادمین اصلی و مدیران گروه</p></div>'
             '<nav><a class="btn ghost" href="/">بازگشت به پنل</a></nav></div>']
    for title,intro,items in HELP:
        parts.append(f'<section class="card"><h2>{escape(title)}</h2><p>{escape(intro)}</p>')
        for cmd,desc in items:
            parts.append(f'<div class="cmd"><code>{escape(cmd)}</code><p>{escape(desc)}</p></div>')
        parts.append('</section>')
    return page(''.join(parts))


def word_rows(words,save_action,delete_action,hidden_html=''):
    rows = ''
    for word,answers in words.items():
        ans_text = '\n'.join(str(a) for a in answers)
        rows += (f'<details class="wordrow"><summary>{escape(str(word))} ({len(answers)} جواب)</summary>'
                 f'<p class="answers">{escape(ans_text)}</p>'
                 f'<form class="block" method="post" action="{save_action}">{hidden_html}'
                 f'<input type="hidden" name="old_word" value="{escape(str(word),quote=True)}">'
                 f'<label>کلمه<input type="text" name="word" value="{escape(str(word),quote=True)}" required></label>'
                 f'<label>جواب‌ها (هر جواب یک خط)<textarea name="answers" rows="4" required>{escape(ans_text)}</textarea></label>'
                 '<div><button>ذخیره تغییرات</button></div></form>'
                 f'<form method="post" action="{delete_action}">{hidden_html}<input type="hidden" name="word" value="{escape(str(word),quote=True)}"><button class="danger">حذف</button></form>'
                 '</details>')
    return rows


async def start(host,port,password,api):
    """api: groups(), stats(), subscribe/cancel/toggle, broadcast(text), broadcast_status(), join(target), leave(target)"""
    sessions,failures = {},[]
    group_sessions,group_failures = {},[]

    def idle_status():
        fn = getattr(api,'broadcast_status',None)
        if fn:
            try:return fn()
            except Exception:pass
        return {'running':False,'done':False,'total':0,'sent':0,'failed':0,'current':'','errors':[]}

    def token_gid(request):
        fn = getattr(api,'group_by_token',None)
        if not fn:return None
        seg = request.path.strip('/').split('/')[0] if request.path.strip('/') else ''
        if not seg or seg in ('login','help','group','broadcast','subscribe','cancel','toggle','join','leave','block-user','unblock-user'):return None
        try:return fn(seg)
        except Exception:return None

    def main_authed(request):
        return sessions.get(request.cookies.get('sid'),0) >= time.time()

    def group_authed(request,gid):
        if main_authed(request):return True
        info = group_sessions.get(request.cookies.get('gsid'))
        return bool(info and info[0] == gid and info[1] >= time.time())

    @web.middleware
    async def auth(request,handler):
        if request.path != '/login' and not token_gid(request) and sessions.get(request.cookies.get('sid'),0) < time.time():raise web.HTTPSeeOther('/login')
        return await handler(request)

    async def login_page(request):
        return page('<div class="card login"><h1>ورود به پنل</h1><p class="muted">پنل مدیریت ربات آرنو</p><form method="post"><label>رمز <input type="password" name="password" autofocus required></label><button>ورود</button></form></div>')

    async def login(request):
        now = time.time()
        failures[:] = [t for t in failures if now - t < 60]
        if len(failures) >= 5:return web.Response(status=429,text='تلاش زیاد؛ یک دقیقه بعد دوباره امتحان کنید.')
        given = str((await request.post()).get('password',''))
        if not hmac.compare_digest(given.encode(),password.encode()):
            failures.append(now)
            return web.Response(status=403,text='رمز اشتباه است.')
        for sid in [s for s,expires in sessions.items() if expires < now]:del sessions[sid]
        sid = secrets.token_urlsafe(32)
        sessions[sid] = now + 12 * 3600
        response = web.HTTPSeeOther('/')
        response.set_cookie('sid',sid,httponly=True,samesite='Strict',max_age=12 * 3600)
        raise response

    async def logout(request):
        sessions.pop(request.cookies['sid'],None)
        raise web.HTTPSeeOther('/login')

    async def index(request):
        rows = ''
        for g in api.groups():
            hidden = f'<input type="hidden" name="gid" value="{escape(g["id"])}">'
            dot = ' on' if g['active'] else ''
            status = 'روشن' if g['active'] else 'خاموش'
            rows += (f'<tr><td>{escape(g["name"])}<br><small dir="ltr">{escape(g["id"])}</small></td>'
                f'<td><span class="dot{dot}"></span>{status}</td>'
                f'<td>{escape(g["plan"])}</td><td>{g["messages"]}</td><td>'
                f'<form method="get" action="/group">{hidden}<button class="ghost">جزئیات</button></form>'
                f'<form method="post" action="/subscribe">{hidden}<input type="number" name="days" min="1" max="3650" value="30" aria-label="تعداد روز"><button class="ghost">افزودن روز</button></form>'
                + (f'<form method="post" action="/cancel" onsubmit="return confirm(\'اشتراک این گروه قطع شود؟\')">{hidden}<button class="ghost">قطع اشتراک</button></form>' if g['premium'] else '')
                + f'<form method="post" action="/toggle">{hidden}<button class="ghost">{"خاموش کردن ربات" if g["active"] else "روشن کردن ربات"}</button></form>'
                + f'<form method="post" action="/leave" onsubmit="return confirm(\'ربات از این گروه خارج شود؟\')">{hidden}<button class="danger">خروج ربات از گروه</button></form></td></tr>')
        stats = ''.join(f'<div><b>{escape(str(v))}</b><span>{escape(k)}</span></div>' for k,v in api.stats().items())
        msg = request.query.get('msg','')
        banner = f'<p class="msg">{escape(msg)}</p>' if msg else ''
        blocked_fn = getattr(api,'blocked_users',None)
        try:blocked_ids = list(blocked_fn()) if blocked_fn else []
        except Exception:blocked_ids = []
        chips = ''.join(f'<span class="chip"><span dir="ltr">{escape(str(uid))}</span><form method="post" action="/unblock-user"><input type="hidden" name="uid" value="{escape(str(uid))}"><button class="ghost">رفع مسدودی</button></form></span>' for uid in blocked_ids)
        blocked_html = f'<div class="chips">{chips}</div>' if chips else '<p class="muted">کاربر مسدودی نیست</p>'
        spk_fn = getattr(api,'speaker_words',None)
        try:spk_words = spk_fn() if spk_fn else {}
        except Exception:spk_words = {}
        if not isinstance(spk_words,dict):spk_words = {}
        spk_rows = word_rows(spk_words,'/speaker-words','/speaker-words/delete')
        def_fn = getattr(api,'default_speaker_words',None)
        try:defaults = def_fn() if def_fn else {}
        except Exception:defaults = {}
        if not isinstance(defaults,dict):defaults = {}
        def_rows = ''.join(f'<div class="kv"><span>{escape(str(w))}</span><b>{escape(" | ".join(str(a) for a in ans))}</b></div>' for w,ans in defaults.items() if w not in spk_words)
        defaults_html = ('<h3 style="margin:16px 0 4px">کلمات پیش‌فرض سخنگو</h3>'
                         + (def_rows or '<p class="muted">کلمه پیش‌فرض دیگری نیست</p>')
                         + '<p class="muted">برای تغییر جواب هر کلمه پیش‌فرض، همان کلمه را در فرم بالا با جواب جدید ثبت کنید؛ حذف نسخه ذخیره‌شده آن را به پیش‌فرض برمی‌گرداند</p>') if def_rows else ''
        learned_fn = getattr(api,'learned_speaker_words',None)
        try:learned = learned_fn() if learned_fn else {}
        except Exception:learned = {}
        if not isinstance(learned,dict):learned = {}
        learned_rows = ''.join(f'<div class="kv"><span>{escape(str(w))}</span><b>{escape(" | ".join(str(a) for a in ans))}</b></div>' for w,ans in learned.items())
        learned_html = ('<h3 style="margin:16px 0 4px">کلمات آموخته‌شده در گروه‌ها</h3>'
                        + (learned_rows or '<p class="muted">کلمه آموخته‌شده‌ای با نجوا ثبت نشده است</p>')) if learned_fn else ''
        speaker_section = ('<section class="card"><h2>سخنگوی عمومی (همه گروه‌ها)</h2><p>وقتی کاربری این کلمه را بگوید، ربات در همه گروه‌ها یکی از جواب‌ها را به‌صورت تصادفی می‌گوید</p>'
                           + (spk_rows or '<p class="muted">کلمه سخنگوی عمومی ثبت نشده است</p>')
                           + '<form class="block" method="post" action="/speaker-words"><label>کلمه<input type="text" name="word" required placeholder="مثل شعار"></label><label>جواب‌ها (هر جواب یک خط)<textarea name="answers" rows="4" required></textarea></label><div><button>ثبت کلمه سخنگو</button></div></form>'
                           + defaults_html + learned_html + '</section>')
        return page(
            '<div class="head"><div><h1>پنل مدیریت ربات آرنو</h1><p class="muted">گروه‌ها، اشتراک‌ها و پیام همگانی</p></div>'
            '<nav><a class="btn ghost" href="/help">راهنما</a><form method="post" action="/logout"><button class="ghost">خروج</button></form></nav></div>'
            + banner
            + f'<section class="card stats">{stats or "<span>هنوز آماری ثبت نشده است</span>"}</section>'
            '<section class="card"><h2>گروه‌ها</h2><div class="scroll"><table><tr><th>گروه</th><th>وضعیت</th><th>اشتراک</th><th>پیام‌ها</th><th>مدیریت</th></tr>'
            + (rows or '<tr><td colspan="5">هنوز گروهی ثبت نشده است.</td></tr>') + '</table></div></section>'
            '<section class="card"><h2>عضویت و خروج ربات از گروه</h2><p>لینک گروه، لینک دعوت مثل splus.ir/joingroup/xxxxx یا splus.ir/joinchat/xxxxx، @یوزرنیم یا آیدی عددی گروه را بدهید؛ برای خروج هم همین لینک کافی است.</p>'
            '<form method="post" action="/join"><input type="text" name="target" dir="ltr" required placeholder="https://splus.ir/example" aria-label="لینک یا آیدی گروه">'
            '<button>عضو کردن ربات</button><button class="danger" formaction="/leave" onclick="return confirm(\'ربات از این گروه خارج شود؟\')">خروج ربات</button></form></section>'
            '<section class="card"><h2>مسدودکردن کاربر با آیدی</h2><p>کاربر مسدود در همه گروه‌ها نادیده گرفته می‌شود و ربات به پیام‌هایش جواب نمی‌دهد</p>'
            '<form method="post" action="/block-user"><input type="text" name="uid" dir="ltr" inputmode="numeric" required placeholder="12345678" aria-label="آیدی عددی کاربر"><button class="danger">مسدود کردن</button></form>'
            + blocked_html + '</section>'
            + speaker_section
            + BROADCAST_SECTION)

    async def broadcast_start(request):
        text = str((await request.post()).get('text','')).strip()
        starter = getattr(api,'broadcast',None)
        if starter is None or not text:return web.json_response({'error':'متن پیام همگانی خالی است'},status=400)
        try:await starter(text)
        except ValueError:return web.json_response({'error':'ارسال همگانی در حال انجام است'},status=409)
        return web.json_response(idle_status())

    async def broadcast_status(request):
        return web.json_response(idle_status())

    def feedback(text):
        raise web.HTTPSeeOther('/?msg=' + quote(str(text)))

    def speaker_words_handler(which):
        async def handler(request):
            fn = getattr(api,which,None)
            form = await request.post()
            word = str(form.get('word','')).strip()
            if fn is None or not word:feedback('کلمه درست وارد نشده است')
            try:
                if which == 'save_speaker_word':result = await fn(word,[l for l in str(form.get('answers','')).splitlines() if l.strip()],str(form.get('old_word','')) or None)
                else:result = await fn(word)
            except Exception as e:result = f'انجام نشد: {e}'
            feedback(result or 'انجام شد')
        return handler

    async def join_leave(which):
        async def handler(request):
            fn = getattr(api,which,None)
            form = await request.post()
            target = str(form.get('target','')).strip() or str(form.get('gid','')).strip() or str(form.get('uid','')).strip()
            if fn is None or not target:feedback('آیدی درست وارد نشده است' if 'user' in which else 'لینک یا آیدی گروه درست وارد نشده است')
            try:result = await fn(target) or 'انجام شد'
            except Exception as e:result = f'انجام نشد: {e}'
            feedback(result)
        return handler

    async def group_detail(request):
        fn = getattr(api,'group_detail',None)
        gid = request.query.get('gid','')
        if fn is None or not gid:raise web.HTTPNotFound(text='جزئیات گروه پیدا نشد.')
        try:g = fn(gid)
        except (KeyError,ValueError):raise web.HTTPNotFound(text='جزئیات گروه پیدا نشد.')
        if not g:raise web.HTTPNotFound(text='جزئیات گروه پیدا نشد.')
        rows = [
            ('وضعیت','روشن' if g.get('active') else 'خاموش'),
            ('ربات از گروه خارج شده است؟','بله' if g.get('left') else 'خیر'),
            ('اشتراک',g.get('plan','-')),
            ('شروع فعالیت ربات در گروه',g.get('date','-')),
            ('آیدی مالک گروه در ربات',g.get('owner') or '-'),
            ('تعداد ادمین‌ها',g.get('admins',0)),
            ('تعداد ادمین‌های ویژه',g.get('full_admins',0)),
            ('تعداد کاربران ثبت‌شده',g.get('users',0)),
            ('پیام‌های گروه امروز',g.get('daily',0)),
            ('پیام‌های گروه این هفته',g.get('weekly',0)),
            ('پیام‌های گروه این ماه',g.get('monthly',0)),
            ('کل پیام‌های گروه',g.get('messages',0)),
            ('پیام‌های ارسالی ربات امروز',g.get('bot_daily',0)),
            ('پیام‌های اخیر ثبت‌شده ربات',g.get('bot_recent',0)),
            ('کاربر در فهرست سکوت',g.get('silent',0)),
            ('کاربر در فهرست کیل',g.get('black',0)),
            ('کاربر در فهرست معاف',g.get('exempt',0)),
            ('کلمه فیلترشده',g.get('filters',0)),
            ('کانال جوین اجباری',g.get('channels',0)),
            ('تایمر فعال',g.get('timers',0)),
        ]
        panel_url = f"{request.scheme}://{request.host}"
        if g.get('panel_token'):
            group_link = f"{panel_url}/{g['panel_token']}"
            cred_rows = ''.join(
                f'<div class="cred"><span>{escape(label)}</span><input type="text" dir="ltr" readonly value="{escape(value,quote=True)}">'
                '<button type="button" class="ghost" onclick="navigator.clipboard&&navigator.clipboard.writeText(this.previousElementSibling.value)">کپی</button></div>'
                for label,value in (('لینک پنل گروه',group_link),('یوزرنیم پنل گروه',str(g.get('panel_user') or '-')),('رمز پنل گروه',str(g.get('panel_pass') or '-'))))
            creds_card = ('<section class="card"><h2>پنل اختصاصی این گروه</h2><p>این لینک جدا از پنل اصلی است، فقط تنظیمات همین گروه را نشان می‌دهد و فقط وقتی گروه اشتراک ویژه دارد کار می‌کند؛ برای ورود به آن یوزرنیم و رمز مخصوص همین گروه را بزنید</p>'
                          + cred_rows + '</section>')
        else:
            creds_card = '<section class="card"><h2>پنل اختصاصی این گروه</h2><p>این گروه اشتراک ویژه ندارد و پنل اختصاصی ندارد</p></section>'
        return render_group(request,g,gid,rows,'/group',creds_card,'<nav><a class="btn ghost" href="/">بازگشت به پنل</a></nav>')

    def render_group(request,g,gid,rows,base,creds_html,back_html):
        msg = request.query.get('msg','')
        banner = f'<p class="msg">{escape(msg)}</p>' if msg else ''
        hidden_gid = f'<input type="hidden" name="gid" value="{escape(str(gid),quote=True)}">'
        photo_html = ''
        if g.get('baner_photo'):
            banner_src = f'{base}/banner-image?gid={quote(str(gid))}' if base == '/group' else f'{base}/banner-image'
            photo_html = (f'<p><img class="banner-img" alt="عکس بنر گروه" src="{escape(banner_src,quote=True)}"></p>'
                          f'<form method="post" action="{base}/banner-photo/clear" onsubmit="return confirm(\'عکس بنر این گروه حذف شود؟\')">{hidden_gid}<button class="danger">حذف عکس بنر</button></form>')
        toggles = ''.join(f'<label><input type="checkbox" name="s_{escape(str(idx),quote=True)}"{" checked" if on else ""}> {escape(str(name))}</label>' for name,idx,on in (g.get('settings') or []))
        custom_rows = word_rows(g.get('custom_words') or {},f'{base}/custom',f'{base}/custom/delete',hidden_gid)
        custom_section = ('<section class="card"><h2>کلمات سفارشی و جواب‌های ربات</h2><p>وقتی کاربری این کلمه را بگوید، ربات یکی از جواب‌های زیر را به‌صورت تصادفی می‌گوید</p>'
                          + (custom_rows or '<p class="muted">کلمه سفارشی ثبت نشده است</p>')
                          + f'<form class="block" method="post" action="{base}/custom">' + hidden_gid
                          + '<label>کلمه<input type="text" name="word" required placeholder="مثل قیمت"></label>'
                          + '<label>جواب‌ها (هر جواب یک خط)<textarea name="answers" rows="4" required></textarea></label>'
                          + '<div><button>ثبت کلمه و جواب‌ها</button></div></form></section>')
        title = 'جزئیات گروه' if base == '/group' else 'پنل گروه'
        body = (f'<div class="head"><div><h1>{title}</h1><p class="muted">همه اطلاعات ثبت‌شده این گروه در ربات</p></div>{back_html}</div>'
                + banner
                + f'<section class="card"><h2>{escape(str(g.get("name","-")))}</h2><p><small dir="ltr">{escape(str(g.get("id",gid)))}</small></p>'
                + ''.join(f'<div class="kv"><span>{escape(k)}</span><b>{escape(str(v))}</b></div>' for k,v in rows)
                + '</section>'
                + creds_html
                + '<section class="card"><h2>قوانین و بنر همین گروه</h2>'
                f'<form class="block" method="post" action="{base}/texts">' + hidden_gid
                + f'<label>قوانین گروه<textarea name="rols" rows="6">{escape(str(g.get("rols","")))}</textarea></label>'
                + f'<label>متن بنر گروه<textarea name="baner" rows="4">{escape(str(g.get("baner","")))}</textarea></label>'
                + photo_html
                + '<div><button>ذخیره قوانین و بنر</button></div></form></section>'
                + custom_section
                + '<section class="card"><h2>فعال و غیرفعال کردن قابلیت‌های گروه</h2>'
                f'<form class="block" method="post" action="{base}/settings">' + hidden_gid
                + f'<div class="toggles">{toggles}</div><div><button>ذخیره تنظیمات</button></div></form></section>')
        return page(body)

    def resolve_token_group(token):
        fn_by = getattr(api,'group_by_token',None)
        gid = fn_by(token) if fn_by else None
        if not gid:return None,None
        fn = getattr(api,'group_detail',None)
        try:g = fn(gid) if fn else None
        except Exception:g = None
        return gid,g

    async def group_panel_page(request):
        token = request.match_info['token']
        gid,g = resolve_token_group(token)
        if not gid or not g:raise web.HTTPNotFound(text='پنل این گروه پیدا نشد.')
        if not g.get('premium'):
            resp = page('<section class="card"><h2>پنل این گروه</h2><p>این پنل مخصوص گروه‌های با اشتراک ویژه است و این گروه اشتراک ویژه ندارد.</p></section>')
            resp.set_status(403)
            return resp
        rows = [
            ('وضعیت','روشن' if g.get('active') else 'خاموش'),
            ('ربات از گروه خارج شده است؟','بله' if g.get('left') else 'خیر'),
            ('اشتراک',g.get('plan','-')),
            ('شروع فعالیت ربات در گروه',g.get('date','-')),
            ('آیدی مالک گروه در ربات',g.get('owner') or '-'),
            ('تعداد ادمین‌ها',g.get('admins',0)),
            ('تعداد ادمین‌های ویژه',g.get('full_admins',0)),
            ('تعداد کاربران ثبت‌شده',g.get('users',0)),
            ('پیام‌های گروه امروز',g.get('daily',0)),
            ('پیام‌های گروه این هفته',g.get('weekly',0)),
            ('پیام‌های گروه این ماه',g.get('monthly',0)),
            ('کل پیام‌های گروه',g.get('messages',0)),
            ('پیام‌های ارسالی ربات امروز',g.get('bot_daily',0)),
            ('پیام‌های اخیر ثبت‌شده ربات',g.get('bot_recent',0)),
            ('کاربر در فهرست سکوت',g.get('silent',0)),
            ('کاربر در فهرست کیل',g.get('black',0)),
            ('کاربر در فهرست معاف',g.get('exempt',0)),
            ('کلمه فیلترشده',g.get('filters',0)),
            ('کانال جوین اجباری',g.get('channels',0)),
            ('تایمر فعال',g.get('timers',0)),
        ]
        if not group_authed(request,gid):
            return page(f'<div class="card login"><h1>ورود به پنل گروه</h1><p class="muted">{escape(str(g.get("name","-")))}</p><form method="post" action="/{token}/login"><label>یوزرنیم <input type="text" name="username" dir="ltr" autocomplete="username" autofocus required></label><label>رمز <input type="password" name="password" autocomplete="current-password" required></label><button>ورود</button></form></div>')
        back = f'<nav><form method="post" action="/{token}/logout"><button class="ghost">خروج از پنل گروه</button></form></nav>'
        return render_group(request,g,gid,rows,f'/{token}','',back)

    async def group_login(request):
        token = request.match_info['token']
        gid,g = resolve_token_group(token)
        if not gid or not g or not g.get('premium'):raise web.HTTPNotFound(text='پنل این گروه پیدا نشد.')
        now = time.time()
        group_failures[:] = [t for t in group_failures if now - t < 60]
        if len(group_failures) >= 5:return web.Response(status=429,text='تلاش زیاد؛ یک دقیقه بعد دوباره امتحان کنید.')
        form = await request.post()
        fn = getattr(api,'check_group_login',None)
        ok = False
        if fn:
            try:ok = await fn(gid,str(form.get('username','')),str(form.get('password','')))
            except Exception:ok = False
        if not ok:
            group_failures.append(now)
            return web.Response(status=403,text='یوزرنیم یا رمز اشتباه است.')
        for sid in [s for s,(sgid,exp) in group_sessions.items() if exp < now]:del group_sessions[sid]
        sid = secrets.token_urlsafe(32)
        group_sessions[sid] = (gid,now + 12 * 3600)
        response = web.HTTPSeeOther('/' + token)
        response.set_cookie('gsid',sid,httponly=True,samesite='Strict',max_age=12 * 3600)
        raise response

    async def group_logout(request):
        token = request.match_info['token']
        group_sessions.pop(request.cookies.get('gsid'),None)
        response = web.HTTPSeeOther('/' + token)
        response.del_cookie('gsid')
        raise response

    def feedback_to(url,text):
        raise web.HTTPSeeOther(url + ('&msg=' if '?' in url else '?msg=') + quote(str(text)))

    async def group_save(which,from_token=False):
        async def handler(request):
            fn = getattr(api,which,None)
            form = await request.post()
            if from_token:
                token = request.match_info['token']
                gid,g = resolve_token_group(token)
                url = '/' + quote(token)
                if not gid or not g:feedback_to(url,'گروه پیدا نشد.')
                if not g.get('premium'):feedback_to(url,'این پنل مخصوص گروه‌های با اشتراک ویژه است.')
                if not group_authed(request,gid):feedback_to(url,'برای ویرایش اول وارد پنل گروه شوید.')
            else:
                gid = str(form.get('gid','')).strip()
                url = '/group?gid=' + quote(gid)
            if fn is None or not gid:feedback_to(url,'گروه پیدا نشد.')
            try:
                if which == 'save_group_texts':result = await fn(gid,str(form.get('rols','')),str(form.get('baner','')))
                elif which == 'save_group_settings':result = await fn(gid,[int(k[2:]) for k in form.keys() if k.startswith('s_') and k[2:].isdigit()])
                elif which == 'save_group_custom':result = await fn(gid,str(form.get('word','')),[l for l in str(form.get('answers','')).splitlines() if l.strip()],str(form.get('old_word','')) or None)
                elif which == 'delete_group_custom':result = await fn(gid,str(form.get('word','')))
                else:result = await fn(gid)
            except Exception as e:result = f'انجام نشد: {e}'
            feedback_to(url,result or 'انجام شد')
        return handler

    async def banner_image(request):
        fn = getattr(api,'banner_photo_bytes',None)
        gid = request.query.get('gid','')
        if fn is None or not gid:raise web.HTTPNotFound(text='عکس بنر پیدا نشد.')
        try:data = await fn(gid)
        except Exception:data = None
        if not data:raise web.HTTPNotFound(text='عکس بنر پیدا نشد.')
        return web.Response(body=data,content_type='image/jpeg')

    async def banner_image_token(request):
        token = request.match_info['token']
        gid,g = resolve_token_group(token)
        if not gid or not g or not g.get('premium') or not group_authed(request,gid):raise web.HTTPNotFound(text='عکس بنر پیدا نشد.')
        fn = getattr(api,'banner_photo_bytes',None)
        if fn is None:raise web.HTTPNotFound(text='عکس بنر پیدا نشد.')
        try:data = await fn(gid)
        except Exception:data = None
        if not data:raise web.HTTPNotFound(text='عکس بنر پیدا نشد.')
        return web.Response(body=data,content_type='image/jpeg')

    async def help_handler(request):
        return help_page()

    def action(run):
        async def handler(request):
            try:await run(await request.post())
            except (KeyError,ValueError):raise web.HTTPBadRequest(text='درخواست نامعتبر است.')
            raise web.HTTPSeeOther('/')
        return handler

    app = web.Application(middlewares=[auth])
    app.add_routes([
        web.get('/login',login_page),web.post('/login',login),web.post('/logout',logout),web.get('/',index),web.get('/help',help_handler),web.get('/group',group_detail),
        web.post('/subscribe',action(lambda f:api.subscribe(f['gid'],int(f['days'])))),
        web.post('/cancel',action(lambda f:api.cancel(f['gid']))),
        web.post('/toggle',action(lambda f:api.toggle(f['gid']))),
        web.post('/broadcast',broadcast_start),web.get('/broadcast/status',broadcast_status),
        web.post('/join',await join_leave('join')),web.post('/leave',await join_leave('leave')),
        web.post('/block-user',await join_leave('block_user')),web.post('/unblock-user',await join_leave('unblock_user')),
        web.post('/speaker-words',speaker_words_handler('save_speaker_word')),web.post('/speaker-words/delete',speaker_words_handler('delete_speaker_word')),
        web.post('/group/texts',await group_save('save_group_texts')),web.post('/group/settings',await group_save('save_group_settings')),web.post('/group/banner-photo/clear',await group_save('clear_banner_photo')),
        web.post('/group/custom',await group_save('save_group_custom')),web.post('/group/custom/delete',await group_save('delete_group_custom')),
        web.get('/group/banner-image',banner_image),
        web.get('/{token}',group_panel_page),
        web.post('/{token}/texts',await group_save('save_group_texts',True)),web.post('/{token}/settings',await group_save('save_group_settings',True)),web.post('/{token}/banner-photo/clear',await group_save('clear_banner_photo',True)),
        web.post('/{token}/custom',await group_save('save_group_custom',True)),web.post('/{token}/custom/delete',await group_save('delete_group_custom',True)),
        web.get('/{token}/banner-image',banner_image_token),
        web.post('/{token}/login',group_login),web.post('/{token}/logout',group_logout),
    ])
    runner = web.AppRunner(app,access_log=None)
    await runner.setup()
    await web.TCPSite(runner,host,port).start()
    return runner
