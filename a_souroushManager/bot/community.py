import hashlib
import random
import re
import secrets
import time
from .constants import FREE_ANSWERS
from .config import MAX_DAYS

HELP = """راهنما پیو • مسابقه • جواب ۱۲ • امتیازم
خرید اشتراک • راهنما مدیریت اعضا
نظرسنجی کجا؟ | شمال | جنوب
رای ۱ • نتیجه رای • پایان رای
حالت آهسته ۱۰ • وضعیت مدیریت • راهنما حفاظت"""
PROTECT = """قفل شب ۲۳:۳۰ ۰۷:۰۰ • قفل اضطراری ۱۵
محافظ تازه وارد ۵ • ضد هجوم روشن
سکوت ۱۰ دقیقه • پرونده • وضعیت حفاظت • رخدادها
گزارش های باز • بستن گزارش ۱۲ • بررسی دسترسی"""
MEMBERS = """مالک با «ویژه» مدیر کامل تعیین می‌کند. «ارتقا» برای مدیر عادی است.
مدیر کامل در گروه ویژه روی پیام عضو پاسخ دهد
اخطار • حذف اخطار • اخراج • بن • رفع محدودیت
میوت ۱۰ دقیقه • حذف میوت • سکوت • حذف سکوت
معاف • حذف معاف • کیل • حذف کیل • پرونده
کیل یعنی لیست سیاه واقعی. برای بازی بنویس شلیک
تگ • تگ مدیران • تگ فعال • تگ تصادفی • تگ همه • لغو تگ"""

def normalize(text):
    return ' '.join(text.translate(str.maketrans('يكآ‌','یکا ','ـ')).lower().split()).rstrip(' ؟?!.،')

def seed(store):
    basics = store.get('defaults',{})
    for k,v in FREE_ANSWERS.items():basics.setdefault(normalize(k),list(v))
    for line in PHRASES.splitlines():
        key,*answers = line.split('|')
        basics.setdefault(normalize(key),answers)
    store.set('defaults',basics)
    store.flush()
    return basics

def issue(g,gid,days):
    if not 1<=days<=MAX_DAYS:raise ValueError
    token = secrets.token_hex(12)
    g['voucher'] = dict(digest=hashlib.sha256(token.encode()).hexdigest(),days=days,expires=int(time.time())+604800)
    return f'کد یک بار مصرف با اعتبار هفت روز برای {days} روز اشتراک\nفعال‌سازی {gid} {token}'

def redeem(g,token):
    v = g.get('voucher')
    if not v or time.time()>=v['expires']:return 0
    if not secrets.compare_digest(v['digest'],hashlib.sha256(token.encode()).hexdigest()):return 0
    del g['voucher']
    return v['days']

def log(g,actor,text,key='moderation_log'):
    rows = g.setdefault(key,[])
    rows.append(time.strftime('%Y/%m/%d %H:%M')+f' | {actor} | {text}')
    if len(rows)>100:rows.pop(0)

def link(msg):
    text = re.sub(r'[\u200b-\u200f\u2060\ufeff]','',msg.message or '')
    return any(type(e).__name__ in ('MessageEntityUrl','MessageEntityTextUrl') for e in msg.entities or []) or bool(
        re.search(r'https?://|www\.|[\w-]+\.(?:ir|com|net|org|io|me|biz|ru|dev|shop|xyz|app|co|info|site|online|ایران)\b',text,re.I))

def locked(g,now):
    if g.get('emergency_until',0)>now:return True
    if not g.get('night'):return False
    a,b = g['night']
    local = time.localtime(now)
    m = local.tm_hour*60+local.tm_min
    return a<=m<b if a<b else m>=a or m<b

def expire(g,now):
    for key in ('new_until','raid_members','silent_until'):
        rows = g.get(key,{})
        for uid,t in list(rows.items()):
            if now>=t:
                rows.pop(uid)
                if key=='silent_until':g['silent_list'].pop(uid,None)

def arrivals(g,ids,recent,now):
    if g.get('raid_enabled'):
        for uid,t in list(recent.items()):
            if now-t>=60:del recent[uid]
        recent.update({str(uid):now for uid in ids})
        if len(recent)>=10:
            if g.get('raid_until',0)<=now:log(g,'ربات','هجوم')
            g['raid_until']=now+300
            g.setdefault('raid_members',{}).update({key:now+300 for key in recent})
    for uid in ids:
        if g.get('new_minutes'):g.setdefault('new_until',{})[str(uid)]=now+60*g['new_minutes']
        if g.get('raid_until',0)>now:g.setdefault('raid_members',{})[str(uid)]=now+300

def results(p):
    votes = list(p['votes'].values())
    return '\n'.join([p['question']]+[f'{i}. {o} — {votes.count(i)} رأی' for i,o in enumerate(p['options'],1)]+[f'مشارکت {len(votes)} نفر'])

def activity(g,actor,admin,premium,text,now):
    uid = str(actor)
    cmd,_,arg = text.partition(' ')
    if text=='راهنما گروه':return HELP
    if text=='راهنما حفاظت':return PROTECT
    if text=='راهنما مدیریت اعضا':return MEMBERS
    if admin and text in ('بازی روشن','بازی خاموش'):
        g['games']=text.endswith('روشن')
        g.pop('quiz',None)
        return text
    poll = g.get('poll')
    if admin and cmd=='نظرسنجی':
        if poll:return 'ابتدا پایان رای را بفرستید.'
        q,*opts = [part.strip() for part in arg.split('|')]
        if not (0<len(q)<=150 and 2<=len(opts)<=8 and len(set(opts))==len(opts) and all(0<len(o)<=60 for o in opts)):
            return 'نظرسنجی کجا؟ | شمال | جنوب'
        g['poll']=dict(question=q,options=opts,votes={})
        return results(g['poll'])+'\nبرای انتخاب یا تغییر گزینه بنویس رای ۱'
    if text=='نتیجه رای' or admin and text=='پایان رای':
        if not poll:return 'رأی‌گیری فعال نیست.'
        if text=='پایان رای':del g['poll']
        return results(poll)
    if cmd=='رای' and poll:
        if not (len(arg)==1 and arg.isdecimal() and 1<=int(arg)<=len(poll['options'])):return 'گزینه نامعتبر'
        poll['votes'][uid]=int(arg)
        return 'رأی ثبت شد.'
    if g.get('games',True):
        quiz = g.get('quiz',{})
        active = quiz.get('until',0)>now
        if text=='مسابقه':
            if not active:
                a,b = random.randint(3,19),random.randint(2,12)
                g['quiz']=dict(question=f'{a} × {b}',answer=a*b,until=now+60)
            return g['quiz']['question']+' = ؟ یک دقیقه فرصت داری. بنویس جواب عدد'
        if text=='امتیازم':return f"امتیاز مسابقه تو {g.get('scores',{}).get(uid,0)}"
        if active and cmd=='جواب' and arg.isdecimal() and len(arg)<=4:
            if int(arg)!=quiz['answer']:return 'دوباره تلاش کن!'
            del g['quiz']
            scores=g.setdefault('scores',{})
            scores[uid]=scores.get(uid,0)+1
            return f'درست بود! امتیاز تو {scores[uid]}'
    if not admin:return
    if text=='گزارش های باز':
        return '\n'.join(f'#{mid} • کاربر {target}' for mid,target in g.get('open_reports',{}).items()) or 'گزارش باز نداریم.'
    if text.startswith('بستن گزارش '):
        mid = text.split()[-1].lstrip('#')
        if mid.isdecimal() and len(mid)<=20 and g.get('open_reports',{}).pop(str(int(mid)),None):
            log(g,actor,text)
            return 'گزارش بسته شد.'
        return 'گزارش یافت نشد.'
    if not premium:return
    if text=='رخدادها':return '\n'.join(reversed(g.get('moderation_log',[])[-20:])) or 'رخدادی ثبت نشده.'
    if text=='وضعیت مدیریت':
        return f"قفل {g['locks'].count('0')} | فیلتر {len(g['filterlist'])} | سکوت {len(g['silent_list'])} | لیست سیاه {len(g['black_list'])} | فاصله {g.get('slow',0)} ثانیه"
    if text=='وضعیت حفاظت':
        night=' تا '.join(f'{m//60:02}:{m%60:02}' for m in g.get('night',[])) or 'خاموش'
        return f"شب {night} | اضطراری {max(0,g.get('emergency_until',0)-now)} ثانیه | ضد هجوم {bool(g.get('raid_enabled'))} | محافظ {g.get('new_minutes',0)} دقیقه | حذف {g.get('guard_deletes',0)}"
    if text in ('ضد هجوم روشن','ضد هجوم خاموش'):
        g['raid_enabled']=text.endswith('روشن')
        g.pop('raid_until',None)
        g.pop('raid_members',None)
    elif text=='قفل شب خاموش':g.pop('night',None)
    elif text.startswith('قفل شب '):
        match = re.fullmatch(r'قفل شب (\d\d?):(\d\d) (\d\d?):(\d\d)',text)
        if not match:return 'قفل شب ۲۳:۳۰ ۰۷:۰۰'
        a,b,c,d=map(int,match.groups())
        if max(a,c)>23 or max(b,d)>59 or (a,b)==(c,d):return 'زمان نامعتبر'
        g['night']=[60*a+b,60*c+d]
    else:
        name,_,value=text.rpartition(' ')
        if name not in ('قفل اضطراری','محافظ تازه وارد','حالت اهسته'):return
        n=0 if value=='خاموش' else int(value) if value.isdecimal() and len(value)<=4 else -1
        if n<0 or n>(300 if name=='حالت اهسته' else 1440):return 'مدت نامعتبر'
        if name=='حالت اهسته':g['slow']=n
        elif name=='قفل اضطراری':g['emergency_until']=now+60*n
        else:
            g['new_minutes']=n
            if not n:g.pop('new_until',None)
    log(g,actor,text)
    return 'تنظیم شد • '+text

PHRASES = """سلام ربات|سلام، خوش اومدی!|سلام! امروز چه خبر؟
سلام به همه|سلام به جمع دوستان!|خوش اومدی، چه خبر؟
سلام دوستان|درود به روی ماهتون!
سلام علیکم|علیکم‌السلام، خوش اومدی!
خسته نباشی|ممنون، تو هم خسته نباشی.|سلامت باشی!
خسته نباشید|خدا قوت به همه!
خدا قوت|ممنون، همچنین!
روز بخیر|روزت پر از خبرهای خوب.
عصر بخیر|عصرت خوش، وقت یه چای نیست؟
ظهر بخیر|ظهر تو هم بخیر!
وقت بخیر|وقتت به شادی!
شب خوش|خوابت آروم و فردات قشنگ.
صبح همگی بخیر|صبح شما هم بخیر! برنامه امروزتون چیه؟
خداحافظی|تا دیدار بعدی!
فعلا|تا بعد، مراقب خودت باش.
به امید دیدار|به سلامت، زود برگرد!
چه خبر|خبرهای گروه دست شماست، چی شده؟|دارم به مسابقه بعدی فکر می‌کنم!
حالت چطوره|خوبم، تو چطوری؟
خوبم|خوشحالم که خوبی!
عالی‌ام|چه خوب! راز حال خوبت چیه؟
خوشحالم|چه خبر خوبی! دوست داری تعریف کنی؟
دلم گرفته|اگه دوست داری بگو چی شده.
ناراحتم|متأسفم که روز سختی داشتی. دوست داری ازش بگی؟
خسته ام|یه استراحت کوتاه و کمی آب چطوره؟
خوابم میاد|اگه فرصت داری کمی استراحت کن.
گرسنه ام|چه غذایی دوست داری؟
حوصلم سر رفته|مسابقه رو بفرست!|هر کس آخرین فیلم خوبی که دیده رو معرفی کنه!
حوصله ام سر رفته|یه دور مسابقه بازی کنیم؟
دمت گرم|زنده باشی!|خوشحالم کمک کردم.
دستت درد نکنه|خواهش می‌کنم، رفیق!
تشکر|خواهش می‌کنم.
سپاس|پاینده باشی!
خیلی ممنون|خواهش می‌کنم!
قربانت|محبت داری.
لطف داری|ممنون از مهربونیت.
ببخشید|پیش میاد، ممنون که گفتی.
تبریک|مبارک باشه!
تولدمه|تولدت مبارک! برای سال پیش رو چه آرزویی داری؟
عید مبارک|عید شما هم مبارک!
سال نو مبارک|سال تازه پر از سلامتی!
یلدا مبارک|یلداتون گرم و شیرین!
موفق باشی|تو هم موفق باشی!
دوستت دارم|ممنون از محبتت!
کجایی|همین‌جا توی گروه هستم.
هستی|بله، اینجام!
بیداری|بله، آماده‌ام!
اسمت چیه|من آرنو هستم، دستیار گروه.
تو کی هستی|من ربات مدیریت این گروهم. برای آشنایی با دستورها راهنما رو بفرست.
چی بلدی|راهنما گروه رو بفرست.
چطوری بازی کنم|راهنما پیو رو بفرست.
چطور رای بدم|وقتی نظرسنجی فعاله بنویس رای ۱.
چطور اشتراک بخرم|خرید اشتراک رو توی گروه بفرست.
قوانین کجاست|برای دیدن قوانین گروه بنویس قوانین.
یه سوال بپرس|چه مهارتی دوست داری یاد بگیری؟|کدوم شهر رو دوست داری دوباره ببینی؟
یه پیشنهاد بده|هر کس یک کتاب با یک جمله معرفی کنه.|یه نظرسنجی بسازید.
یه معما بگو|چی هرچی ازش برداری بزرگ‌تر می‌شه؟ حدس بزن و بعد پاسخ معما رو بفرست.
پاسخ معما|چاله!
انگیزه بده|کوچک‌ترین کاری که همین پنج دقیقه می‌تونی انجام بدی چیه؟"""
