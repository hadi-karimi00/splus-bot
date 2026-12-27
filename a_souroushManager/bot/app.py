import os
import sys
import base64
import secrets
import getpass
import copy
import random
import time
import re
import traceback
from . import arena, community

# نسخه اصلاح‌شده کتابخانه کنار پروژه، بر نسخه pip مقدم است
_LIB = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'splusthon')
if os.path.isdir(os.path.join(_LIB, 'splusthon')):sys.path.insert(0, _LIB)

import jdatetime, asyncio, requests, json
from datetime import timedelta
from types import SimpleNamespace
from .constants import (
    FREE_TOGGLES, FREE_CREATOR, FREE_COMMANDS, FREE_ANSWERS,
    DEFAULT_SETTING, TIME_UNITS, TOGGLE_ON, TOGGLE_OFF, ST, nots,
    LISTFILTERPRO, ListLocks_R, Listlocks, ListLockNames, Listset, Listkeys,
    TPE, TEGX, TXTP, Types_text, Fonts_text, SPAM_FLOOD_COUNT, SPAM_FLOOD_WINDOW,
    SPAM_REPEAT_COUNT, SPAM_REPEAT_WINDOW, SPAM_COOLDOWN, HANG_LINES, HANG_CHARS, RATES,
    LANGUAGES,
)
from .config import CONFIG, MAX_GROUPS, BUY_TEXT, MAX_DAYS, CODER, SESSION_FILE
from .textapi import get_fun_api, translate_text, is_english_text
from . import textapi, utils, panel
from .database import db, AutoSaveDict
from .moderation import make_moderation_handlers
from .stats import make_stats_handlers
from splusthon import SoroushClient, errors, events, functions
from splusthon import utils as sputils
from splusthon.sessions import StringSession
from splusthon.tl import types
VERSION = '3.5'
GROUPS, USERS, SPK = AutoSaveDict(), AutoSaveDict(), {}
BOTID = None
CREATOR = None
LSms, Arms, Stms, joinusers, checkjoins, spm = {}, {}, {}, {}, {}, {}
spam_last = {}
# در گروه بدون اشتراک فقط همین دستورها به بخش اصلی می‌رسند

def load_session() -> str:
    if os.path.exists(SESSION_FILE):
        with open(SESSION_FILE,'r',encoding='utf-8',errors='replace') as f:
            content = f.read().strip()
            return content.splitlines()[0] if content else ''
    return ''
def save_session(value: str) -> None:
    with open(SESSION_FILE,'w',encoding='utf-8',newline='\n') as f:
        f.write(value.strip())
    os.chmod(SESSION_FILE,0o600)

def make_tag_bio(user: dict, first: bool = True, check_old: bool = True, check_ad: bool = True):
    tag = nots['bio']
    old_tags = db.speak.get('old_bios', [])
    bio = user.get('bio', '') if user else ''
    changed = False
    if tag:
        if first and bio.startswith(tag):
            changed = False
        elif not first and bio.endswith(tag):
            changed = False
        else:
            changed = True
        your_bio = bio.replace(tag, '').strip()
    else:
        your_bio = bio
    if check_old:
        before = len(your_bio)
        for old in old_tags:
            your_bio = your_bio.replace(old.strip(), '').strip()
        your_bio = your_bio.replace(" \u200d", '').strip()
        if len(your_bio) != before:
            changed = True
    if your_bio and check_ad:
        for f in ['@', 'http', '.ir', '.com', 'ربات', 'خرید', 'سازنده']:
            if f in your_bio:
                your_bio = ''
                changed = True
                break
    if first:
        main_bio = f"{tag}\n{your_bio}" if your_bio else tag
        while len(main_bio) >= 150:
            main_bio = main_bio[:-1]
    else:
        main_bio = f"{your_bio}\n{tag}" if your_bio else tag
        while len(main_bio) >= 150:
            main_bio = main_bio[1:]

    return main_bio, changed


def u16(text):
    # آفست انتیتی‌ها در سروش بر حسب UTF-16 است نه تعداد کاراکتر پایتون
    return len(text.encode('utf-16-le')) // 2

def has_word(word,text):
    return re.search(rf'(?<!\w){re.escape(word)}(?!\w)',text,re.I) is not None

def group_code(chat_id):
    return str(chat_id)[::3]

def main(login_only=False):
    sess_str = load_session()
    session = StringSession(sess_str) if sess_str else StringSession()
    try:
        client = SoroushClient(
        session,
        connection_retries=None,
        request_retries=3,
        flood_sleep_threshold=60,
        receive_updates=True,
        catch_up=False,
    )
        client.start(
            phone=CONFIG.get('bot','phone',fallback='') or (lambda: input('شماره تلفن اکانت ربات با کد کشور (مثل 989121234567): ').strip()),
            code_callback=lambda: input('کد ورودی که سروش فرستاد: ').strip(),
            password=lambda: getpass.getpass('رمز دو مرحله‌ای: '),
        )
    except Exception as e:
        print('Error starting client:',e)
        return -1
    global CREATOR, BOTID

    try:BOTID = client.loop.run_until_complete(client.get_me()).id
    except Exception as e:
        print('دریافت شناسه ربات ناموفق بود:',e)
        return -1
    owner = CONFIG.get('bot','admin',fallback='') or utils.find_owner_file()
    while owner in ('','NULL'):
        if not sys.stdin.isatty():
            print('ادمین اصلی مشخص نیست؛ مقدار admin را در config.ini بنویسید.')
            return -1
        owner = input('نام کاربری یا آیدی عددی ادمین اصلی (مثل @username): ').strip()
    if owner.isdecimal():CREATOR = int(owner)
    else:
        try:CREATOR = client.loop.run_until_complete(client.get_entity(owner)).id
        except Exception as e:
            print(f'ادمین {owner} پیدا نشد:',e)
            return -1
    if login_only:
        try:
            if CREATOR==BOTID:
                print('حساب مدیر اصلی باید با حساب ربات متفاوت باشد.')
                return -1
            saved=client.session.save()
            if not saved:return -1
            save_session(saved)
            return 0
        finally:
            client.disconnect()
    utils.writetxt('creator.txt',str(CREATOR))
    def tx(text,num=6):
        match num:
            case 1:text = f"✦ {text}\n"
            case 2:text = f"▸ {text}"
            case 3:text = f"◆ {text}\n"
            case 4:text = f"❰ {text}\n\n"
            case 5:text = f"❖ {text}\n"
            case 6:text = f"◉ {text}\n"
        return text

    textapi.typespeak = utils.handle_text_file().strip()

    global GROUPS,USERS
    spm.clear()
    spam_last.clear()
    GROUPS = db.groups.autosave()
    USERS  = db.users.autosave()
    for gid in list(GROUPS):
        if gid not in USERS:
            USERS[gid] = {}
        LSms[gid], Arms[gid], Stms[gid], joinusers[gid], checkjoins[gid] = [0,1],[],[],[],{}
    SPK.clear()
    saved_speak = db.speak.get('words',{})
    if isinstance(saved_speak,dict):
        for k,v in saved_speak.items():
            if isinstance(v,dict):SPK[str(k)] = v

    def save_spk():
        try:
            db.speak.set('words',json.loads(json.dumps(SPK)))
            db.speak.flush()
        except Exception as e:print(f'[SPEAKER] خطا در ذخیره SPK: {e!r}')

    async def apply_speak_tags(text,chat_id,sender_id,GROUP):
        try:
            ckey,skey = str(chat_id),str(sender_id)
            uinfo = USERS.get(ckey,{}).get(skey) if isinstance(USERS.get(ckey),dict) else None
            nickname = uinfo[2] if uinfo and len(uinfo) > 2 and uinfo[2] else 'بدون لقب'
            origin = uinfo[3] if uinfo and len(uinfo) > 3 and uinfo[3] else 'ناشناس'
            real_name = 'کاربر'
            try:real_name = await getname(client,sender_id)
            except:real_name = 'کاربر'
            gname = GROUP.get('name','') if isinstance(GROUP,dict) else ''
            owner_id = GROUP.get('owner','') if isinstance(GROUP,dict) else ''
            now = jdatetime.datetime.fromtimestamp(utils.get_iran_timestamp())
            reps = {
                '#اسم_کاربر':nickname if nickname != 'بدون لقب' else real_name,
                '#تگ_کاربر':nickname if nickname != 'بدون لقب' else real_name,
                '#لقب':nickname,
                '#اصل':origin,
                '#اسم_گروه':gname or 'گروه',
                '#مالک':str(owner_id) if owner_id else 'مالک',
                '#آیدی_عددی':str(sender_id),
                '#تاریخ':f"{now.year}/{now.month:02d}/{now.day:02d}",
                '#ساعت':f"{now.hour:02d}:{now.minute:02d}:{now.second:02d}",
                '#زمان':f"{now.year}/{now.month:02d}/{now.day:02d} - {now.hour:02d}:{now.minute:02d}",
            }
            for tag,val in reps.items():
                if tag in text:text = text.replace(tag,str(val))
        except Exception as e:print(f'[SPEAKER] خطا در apply_speak_tags: {e!r}')
        return text

    def font_shec(text):
        result = ''
        for ch in text:
            if ch in TXTP:result += ch + '‍‌'
            else:result += ch
        return result

    def font_filter(text):
        result = ''
        for ch in text:
            if ch in TXTP or ch in TEGX:result += ch + 'ܲ'
            else:result += ch
        return result

    def font_close(text):
        result = ''
        first = True
        for ch in text:
            if first:
                result += ch
                first = False
                continue
            if ch in TXTP:result += '‍‌/' + ch
            else:result += ch
        return result

    def font_kesh(text):
        result = ''
        for ch in text:
            if ch in TXTP:
                if ch in ['ا','و','د','ذ','ر','ز','ژ']:result += ch
                else:result += ch + 'ـ' * random.randint(1,3)
            else:result += ch
        return result

    def font_lash(text):
        result = ''
        marks = ['َ','ٕ','ً','ّ','ٌ','ٍ','ٔ','ٰ','ٓ','َ','َ','َ','ٍ','ٖ','ِ','ِ','ِ','ُ']
        for ch in text:
            if ch in TXTP:result += ch + random.choice(marks)
            else:result += ch
        return result

    def font_dots(text):
        result = ''
        for ch in text:
            if ch in TXTP or ch in TEGX:result += ch + '̷'
            else:result += ch
        return result

    def font_circle(text):
        circled_lower = 'ⓐⓑⓒⓓⓔⓕⓖⓗⓘⓙⓚⓛⓜⓝⓞⓟⓠⓡⓢⓣⓤⓥⓦⓧⓨⓩ'
        circled_upper = 'ⒶⒷⒸⒹⒺⒻⒼⒽⒾⒿⓀⓁⓂⓃⓄⓅⓆⓇⓈⓉⓊⓋⓌⓍⓎⓏ'
        result = ''
        for ch in text:
            if 'a' <= ch <= 'z':result += circled_lower[ord(ch) - ord('a')]
            elif 'A' <= ch <= 'Z':result += circled_upper[ord(ch) - ord('A')]
            else:result += ch
        return result

    def font_box(text):
        result = ''
        for ch in text:
            if ch in TXTP:result += ch + '҈'
            else:result += ch
        return result

    def font_stars(text):
        result = ''
        for ch in text:
            if ch in TXTP or ch in TEGX:result += ch + '҉'
            else:result += ch
        return result

    def meta_data_text(text,existing_entities=None):
        if '&' not in text:return text,existing_entities
        ent_list = [copy.copy(e) for e in existing_entities or []]
        tag_map = {
            '6۶':types.MessageEntityTextUrl,
            '1۱':types.MessageEntityCode,
            '2۲':types.MessageEntityBold,
            '3۳':types.MessageEntityItalic,
            '4۴':types.MessageEntityStrike,
            '5۵':types.MessageEntityUnderline,
            '7۷':types.MessageEntitySpoiler,
        }
        for digits,entity_cls in tag_map.items():
            is_link = entity_cls is types.MessageEntityTextUrl
            # & داخل آدرس لینک‌ها نباید تگ حساب شود
            if not is_link and 'http' in text:break
            d = f'[{digits}]'
            tail = r'\((?P<url>[^)\s]+)\)' if is_link else ''
            pattern = re.compile(rf'(?:{d}&(?P<a>.+?)&{d}|&{d}(?P<b>.+?){d}&){tail}',re.S)
            while True:
                m = pattern.search(text)
                if not m:break
                inner = m['a'] or m['b']
                start,end = m.span()
                inner_start = m.start('a' if m['a'] else 'b')
                def move(pos):
                    if pos <= start:return pos
                    if pos >= end:return pos - (end - start) + len(inner)
                    return start + min(max(pos - inner_start,0),len(inner))
                for e in ent_list:
                    a,b = move(e.offset),move(e.offset + e.length)
                    e.offset,e.length = a,b - a
                extra = {'url':m['url']} if is_link else {}
                ent_list.append(entity_cls(offset=start,length=len(inner),**extra))
                text = text[:start] + inner + text[end:]
        return text,ent_list

    def text_make_type(text,style='natual',existing_entities=None):
        markers = ['``','**','__','~~','--','@@','##','http','.ir']
        for m in markers:
            if m in text:return text,existing_entities
        entity = {
            'mono':types.MessageEntityCode,'bold':types.MessageEntityBold,'italic':types.MessageEntityItalic,
            'strike':types.MessageEntityStrike,'underline':types.MessageEntityUnderline,'spoiler':types.MessageEntitySpoiler,
        }.get(style)
        if entity:
            text = text.rstrip()
            return text,list(existing_entities or []) + [entity(offset=0,length=u16(text))]
        return text,existing_entities

    def render_text(text,entities,font,hide_bad):
        # فونت و سانسور طول متن را عوض می‌کنند؛ آفست‌ها همزمان به UTF-16 نگاشت می‌شوند
        bad_index = set()
        if hide_bad and any(bad in text for bad in LISTFILTERPRO):
            for bad in LISTFILTERPRO:
                for m in re.finditer(re.escape(bad),text):bad_index.update(range(*m.span()))
        if font == 'natual' and not bad_index:
            if not entities:return text,None
            offsets = [0] * (len(text) + 1)
            for i,ch in enumerate(text):offsets[i + 1] = offsets[i] + (2 if ord(ch) > 0xFFFF else 1)
            new_entities = []
            for e in entities:
                e = copy.copy(e)
                start,end = offsets[min(e.offset,len(text))],offsets[min(e.offset + e.length,len(text))]
                e.offset,e.length = start,end - start
                new_entities.append(e)
            return text,new_entities or None
        offsets,pieces = [0],[]
        for i,ch in enumerate(text):
            piece = text_make_font(font_filter(ch) if i in bad_index else ch,font)
            pieces.append(piece)
            offsets.append(offsets[-1] + u16(piece))
        new_entities = []
        for e in entities or []:
            e = copy.copy(e)
            start,end = offsets[min(e.offset,len(text))],offsets[min(e.offset + e.length,len(text))]
            e.offset,e.length = start,end - start
            new_entities.append(e)
        return ''.join(pieces),new_entities or None

    def split_message(text,entities,limit=4000):
        if u16(text) <= limit:return [(text,entities)]
        chunks,current = [],''
        for line in text.splitlines(True):
            for i in range(0,len(line),limit // 2):
                part = line[i:i + limit // 2]
                if current and u16(current) + u16(part) > limit:
                    chunks.append(current)
                    current = ''
                current += part
        chunks.append(current)
        result,base = [],0
        for chunk in chunks:
            size,ents = u16(chunk),[]
            for e in entities or []:
                start,end = max(e.offset,base),min(e.offset + e.length,base + size)
                if start < end:
                    e = copy.copy(e)
                    e.offset,e.length = start - base,end - start
                    ents.append(e)
            if chunk.strip():result.append((chunk,ents or None))
            base += size
        return result

    def text_make_font(text,font='natual'):
        match font:
            case 'shec':text = font_shec(text)
            case 'lash':text = font_lash(text)
            case 'kesh':text = font_kesh(text)
            case 'dots':text = font_dots(text)
            case 'circle':text = font_circle(text)
            case 'box':text = font_box(text)
            case 'stars':text = font_stars(text)
        return text

    async def send_message(OBJM,text,message_id = None,metadata = True,entities = None):
        if OBJM.get('silent'):return True
        GROUP = OBJM.get('GROUP',{})
        TIP = OBJM.get('TIP',0)
        setting_keys = OBJM.get('SETTING_KEYS',[])
        if TIP > 3:sleep_mode = 0
        else:sleep_mode = int(setting_keys[15]) if len(setting_keys) > 15 else 0
        types_info = GROUP.get('types',{})
        font = 'natual'
        if sleep_mode == 0:
            if metadata:text,entities = meta_data_text(text,entities)
            if 'http' not in text and '@' not in text:font = types_info.get('font','natual')
        text,entities = render_text(text,entities,font,sleep_mode == 0)
        if sleep_mode == 0:text,entities = text_make_type(text,types_info.get('type','natual'),entities)
        sent_ids = Stms.setdefault(str(OBJM['chat_id']),[])
        for chunk,ents in split_message(text,entities):
            sent = await client.send_message(OBJM['chat_id'],chunk,reply_to=message_id,parse_mode=None,formatting_entities=ents,link_preview=False)
            message_id = None
            if sent and hasattr(sent,'id'):
                sent_ids.append(sent.id)
                try:
                    now = jdatetime.datetime.now()
                    bump(GROUP.setdefault('bot_daily',{}),f"{now.year}-{now.month}-{now.day}",31)
                except Exception:pass
        del sent_ids[:-500]
        return True

    def get_user(chat_id,uid):
        return USERS.setdefault(str(chat_id),{}).setdefault(str(uid),[0,0,'بدون لقب','ناشناس'])

    def reset_user(uid,chat_id):
        if str(uid) in USERS.get(str(chat_id),{}):USERS[str(chat_id)][str(uid)][1] = 0

    def format_msg(template,GROUP):
        now = jdatetime.datetime.now()
        return template.replace('#اسم_گروه',GROUP.get('name','')).replace('#زمان',now.strftime('%H:%M')).replace('#تاریخ',now.strftime('%Y/%m/%d'))

    async def ban_member(chat_id,uid):
        try:
            if isinstance(await client.get_input_entity(chat_id),types.InputPeerChat):await client.kick_participant(chat_id,uid)
            else:await client.edit_permissions(chat_id,uid,view_messages=False)
            return True
        except Exception as e:
            print(f'خطا در بن {uid}:',e)
            return False

    async def set_rights(chat_id,uid,**rights):
        # خروجی: متن هشدار؛ خالی یعنی دسترسی در خود سروش هم اعمال شد
        try:
            await client.edit_admin(chat_id,uid,**rights)
            return ''
        except Exception as e:
            print(f'خطا در تغییر دسترسی {uid}:',e)
            return '\n(فقط در ربات ثبت شد؛ ربات اجازه تغییر ادمین‌های گروه را ندارد)'

    async def is_protected(DICS,tuid,fn,admins=True):
        okicon = DICS['okicon']
        if tuid == BOTID:role = 'من هستم'
        elif tuid == CREATOR or tuid == CODER:role = 'سازنده من هست'
        elif tuid == DICS['OWNER']:role = 'مالک من هست'
        elif str(tuid) in DICS['FULL_ADMINS']:role = 'ادمین ویژه است'
        elif admins and str(tuid) in DICS['ADMINS']:role = 'ادمین است'
        else:return False
        await send_message(DICS,tx(f"کاربر 「 {fn} 」 ایشون {role}. {okicon}",2),DICS['message_id'])
        return True

    async def warn_or_ban(DICS,uid,lock_idx,label):
        GROUP,chat_id,uid_s = DICS['GROUP'],DICS['chat_id'],str(uid)
        user_data = get_user(chat_id,uid)
        max_warn = int(GROUP['locks_warning'][lock_idx])
        user_data[1] += 1
        pscount,icon = user_data[1],'⟁'
        community.log(GROUP,uid,f'اخطار خودکار {pscount}/{max_warn}')
        if pscount >= max_warn:
            user_data[1] = 0
            if uid_s in GROUP['admins']:
                await set_rights(chat_id,uid,is_admin=False)
                GROUP['admins'].pop(uid_s)
            elif await ban_member(chat_id,uid):
                GROUP['actions']['bans'] += 1
                icon = '⦻'
            else:
                user_data[1]=max_warn-1
                icon='بن انجام نشد'
        if int(GROUP['setting'][6]) and int(GROUP['locks_warning_show'][lock_idx]):
            mess = f'▸ {label} ممنوع است 「 {pscount}/{max_warn} 」 {icon}'
            await send_message(DICS,mess,DICS['message_id'],entities=await build_mention_entities(client,[(label,uid)],mess,2))

    def bump(stats,key,keep):
        stats[key] = stats.get(key,0) + 1
        while len(stats) > keep:stats.pop(next(iter(stats)))

    def count_message(chat_id,sender_id,GROUP):
        user = get_user(chat_id,sender_id)
        user[0] += 1
        GROUP['messages'] += 1
        if len(user) < 5:user.append({})
        if not isinstance(user[4],dict):user[4] = {}
        now = jdatetime.datetime.now()
        for stats in (GROUP,user[4]):
            bump(stats.setdefault('daily',{}),f"{now.year}-{now.month}-{now.day}",31)
            bump(stats.setdefault('weekly',{}),f"{now.year}-W{now.isocalendar()[1]}",8)
            bump(stats.setdefault('monthly',{}),f"{now.year}-{now.month}",12)

    def resolve_message_id(event,msg):
        message_id = getattr(event,'message_id',None)
        if message_id is None:
            message_id = getattr(msg,'id',None)
        if message_id is None:
            message_id = getattr(msg,'message_id',None)
        return message_id

    def detect_message_type(msg):
        if not msg or not msg.media:
            return 'text'
        media = msg.media
        media_cls = type(media).__name__
        if media_cls == 'MessageMediaPhoto':
            return 'photo'
        elif media_cls == 'MessageMediaDocument':
            doc = msg.document
            if doc and getattr(doc,'attributes',None):
                attr_names = [type(a).__name__ for a in doc.attributes]
                if 'DocumentAttributeAnimated' in attr_names:
                    return 'gif'
                for attr in doc.attributes:
                    attr_cls = type(attr).__name__
                    if attr_cls == 'DocumentAttributeSticker':
                        return 'sticker'
                    elif attr_cls == 'DocumentAttributeAudio':
                        if getattr(attr,'voice',False):
                            return 'voice'
                        return 'audio'
                    elif attr_cls == 'DocumentAttributeVideo':
                        if getattr(attr,'round_message',False):
                            return 'video_note'
                        return 'video'
                    elif attr_cls == 'DocumentAttributeFilename':
                        fname = (attr.file_name or '').lower()
                        if fname.endswith(('.mp4','.avi','.mov','.mkv')):
                            return 'video'
                        elif fname.endswith(('.mp3','.ogg','.m4a','.wav')):
                            return 'audio'
                        elif fname.endswith(('.jpg','.jpeg','.png','.gif', '.webp')):
                            return 'photo'
                        elif fname.endswith(('.pdf','.doc','.docx','.txt','.zip','.rar','.apk')):
                            return 'file'
            return 'file'
        elif media_cls == 'MessageMediaContact':
            return 'contact'
        elif media_cls == 'MessageMediaGeo':
            return 'location'
        elif media_cls == 'MessageMediaGeoLive':
            return 'live_location'
        elif media_cls == 'MessageMediaVenue':
            return 'venue'
        elif media_cls == 'MessageMediaPoll':
            return 'poll'
        elif media_cls == 'MessageMediaWebPage':
            return 'webpage'
        elif media_cls == 'MessageMediaGame':
            return 'game'
        elif media_cls == 'MessageMediaDice':
            return 'dice'
        elif media_cls == 'MessageMediaStory':
            return 'story'
        elif media_cls == 'MessageMediaInvoice':
            return 'invoice'
        elif media_cls == 'MessageMediaEmpty':
            return 'text'
        else:
            return media_cls.replace('MessageMedia', '').lower() or 'unknown'

    async def getname(client,uid):
        usrobj = None
        try:usrobj = await client.get_entity(uid)
        except:pass
        if usrobj and isinstance(usrobj,types.User):
            fn = usrobj.first_name or usrobj.last_name or 'بدون نام'
            return fn
        return 'بدون نام'

    def time_pass(seconds):
        if seconds < 0:seconds = -seconds;neg = '-'
        else:neg = ''
        if seconds < 60:return f"{neg}{round(seconds,2)} ثانیه"
        elif seconds < 3600:return f"{neg}{round(seconds/60,2)} دقیقه"
        elif seconds < 86400:return f"{neg}{round(seconds/3600,2)} ساعت"
        else:return f"{neg}{round(seconds/86400,2)} روز"

    async def join_link(arg,okicon):
        arg = str(arg).replace('/joingroup/','/joinchat/')
        mess = tx(f"لینک/آیدی نامعتبر است. {okicon}",2)
        name,is_invite = sputils.parse_username(arg)
        if not name:return mess
        try:
            if is_invite:
                await client(functions.messages.ImportChatInviteRequest(name))
                return tx(f"عضو گروه/کانال شدم. {okicon}",2)
            result = await client(functions.contacts.ResolveUsernameRequest(name))
            if result and result.chats:
                chat = result.chats[0]
                await client(functions.channels.JoinChannelRequest(await client.get_input_entity(chat)))
                kind = 'کانال' if getattr(chat,'broadcast',False) else 'گروه'
                return tx(f"عضو {kind} شدم. {okicon}",2)
        except errors.UserAlreadyParticipantError:return tx(f"از قبل عضو هستم. {okicon}",2)
        except errors.InviteRequestSentError:return tx(f"درخواست عضویت ارسال شد. {okicon}",2)
        except errors.InviteHashExpiredError:return tx(f"لینک منقضی شده است. {okicon}",2)
        except (errors.InviteHashInvalidError,errors.UsernameNotOccupiedError,errors.UsernameInvalidError):pass
        except Exception as e:
            print('خطا در جوین:',e)
            err_msg = str(e).lower()
            if 'already_joined' in err_msg or 'already participant' in err_msg:return tx(f"از قبل عضو هستم. {okicon}",2)
            if 'banned' in err_msg or 'private' in err_msg:return tx(f"بن شده‌ام و نمی‌توانم عضو شوم. {okicon}",2)
            return tx(f"خطا در عضویت: {e} {okicon}",2)
        return mess

    async def join_group(client,arg,DICS,okicon,message_id):
        await send_message(DICS,await join_link(arg,okicon),message_id)
        return True

    async def leave_group(client,chat_id,DICS,okicon,message_id):
        await send_message(DICS,tx(f"در حال ترک گروه... {okicon}",2),message_id)
        try:
            await client.kick_participant(chat_id,'me')
            GROUPS[str(chat_id)].update(state=False,left=True)
        except Exception as e:
            print('خطا در لفت:',e)
            await send_message(DICS,tx(f"لفت دادن از گروه ناموفق بود. {okicon}",2),message_id)
        return True

    def is_premium(GROUP):
        return bool(GROUP['timeout']) and GROUP['timeout'] > utils.get_iran_timestamp()

    def add_days(GROUP,days):
        if not 1 <= days <= MAX_DAYS:raise ValueError('days')
        GROUP['timeout'] = max(GROUP['timeout'] or 0,utils.get_iran_timestamp()) + days * 86400
        community.log(GROUP,'اشتراک',f'تمدید {days} روز','plan_history')
        db.groups.flush()

    async def end_subscription(gid,GROUP,reason='قطع دستی'):
        community.log(GROUP,'اشتراک',reason,'plan_history')
        if reason=='قطع دستی':GROUP.pop('voucher',None)
        GROUP['timeout'] = False
        # ضد تبچی گپ را بسته نگه می‌دارد و بدون اشتراک کسی نمی‌تواند باز شود
        if int(GROUP['setting'][4]):
            GROUP['setting'] = GROUP['setting'][:4] + '0' + GROUP['setting'][5:]
            try:await client.edit_permissions(int(gid),send_messages=True)
            except Exception as e:print(f'خطا در باز کردن گپ {gid}:',e)
        db.groups.flush()

    def plan_text(GROUP):
        return f"ویژه، {time_pass(GROUP['timeout'] - utils.get_iran_timestamp())} مانده" if is_premium(GROUP) else 'رایگان'

    async def notify(gid,text):
        try:await client.send_message(int(gid),tx(f"{text} {GROUPS[gid]['types']['ok']}",2),parse_mode=None)
        except Exception as e:print(f'خطا در ارسال پیام به {gid}:',e)

    async def subscribe(gid,days):
        add_days(GROUPS[gid],days)
        await notify(gid,f"اشتراک ویژه گروه {days} روز تمدید شد. برای دیدن دستورها «راهنما» را بفرستید.")

    async def cancel_subscription(gid):
        await end_subscription(gid,GROUPS[gid])
        await notify(gid,"اشتراک ویژه گروه قطع شد؛ قابلیت‌های رایگان فعال می‌مانند.")

    async def toggle_group(gid):
        GROUPS[gid]['state'] = not GROUPS[gid]['state']
        GROUPS[gid]['left'] = False
        db.groups.flush()

    async def broadcast(text):
        if not text:raise ValueError('text')
        sent = 0
        targets = [gid for gid,GROUP in list(GROUPS.items()) if GROUP['state']]
        for index,gid in enumerate(targets):
            try:
                await client.send_message(int(gid),text,parse_mode=None)
                sent += 1
            except Exception as e:print(f'خطا در ارسال همگانی به {gid}:',e)
            if index + 1 < len(targets):await asyncio.sleep(random.randint(1,3))
        return sent

    def global_words():
        words = db.speak.get('global_custom',{})
        return words if isinstance(words,dict) else {}

    async def custom_reply(DICS,command,words,exclude=frozenset()):
        if not words or not command:return False
        for word,answers in words.items():
            if word in exclude:continue
            if answers and has_word(word,command):
                ans = await apply_speak_tags(random.choice(answers),DICS['chat_id'],DICS['sender_id'],DICS.get('GROUP',{}))
                await send_message(DICS,ans,DICS['message_id'])
                return True
        return False

    defaults = community.seed(db.speak)
    last_post, last_reply, joins, report_times = {}, {}, {}, {}

    async def local_reply(d,command):
        settings,gid,g = d['SETTING_KEYS'],d['chat_id'],d['GROUP']
        now = time.monotonic()
        if not int(settings[1]) or now-last_reply.get(gid,-10)<3:return
        words = global_words()
        if await custom_reply(d,command,words):
            last_reply[gid]=now
            return
        answers = []
        if int(settings[3]):
            if await custom_reply(d,command,g.get('custom_words') or {},set(words)):
                last_reply[gid]=now
                return
            answers = [e['answer'] for e in SPK.get(str(gid),{}).get(command,[]) if isinstance(e,dict) and e.get('answer')]
        if not answers and int(settings[2]):answers=defaults.get(community.normalize(command))
        if answers:
            last_reply[gid]=now
            await send_message(d,random.choice(answers),d['message_id'],metadata=False)

    async def extra_text(d,cmd,premium):
        g,uid,chat,mid = d['GROUP'],d['sender_id'],d['chat_id'],d['message_id']
        admin = d['TIP']>=2
        now = utils.get_iran_timestamp()
        text = ' '.join(cmd.replace('‌',' ').replace('ي','ی').replace('ك','ک').replace('أ','ا').split())
        if text in arena.COMMANDS:
            if not g.get('games',True) or uid<=0:return ''
            target = None
            if text in arena.TARGET and d['is_reply']:
                target = await resolvefromreply(client,d['event'].message)
                if target==BOTID or db.blocked.get(str(target)):target=None
            return arena.game.play(chat,mid,uid,text,target) or ''
        if text in ('خرید اشتراک','تمدید اشتراک','تعرفه'):
            return f'شناسه گروه {chat}\n{plan_text(g)}\n{BUY_TEXT}\nفعال‌سازی فقط در خصوصی ربات'
        if admin and text=='بررسی دسترسی':
            try:
                rights=await client.get_permissions(chat,'me')
                labels={'is_admin':'مدیریت','delete_messages':'حذف پیام','ban_users':'محدودیت عضو',
                        'pin_messages':'پین','invite_users':'دعوت','add_admins':'افزودن مدیر'}
                rows=[]
                for key,label in labels.items():
                    value=getattr(rights,key,None)
                    state='نامشخص' if value is None else ('دارد' if value else 'ندارد')
                    rows.append(f'{label} • {state}')
                return '\n'.join(rows)
            except Exception:return 'بررسی دسترسی ناموفق بود.'
        if admin and premium:
            if text in ('ضد هجوم روشن','ضد هجوم خاموش'):joins.pop(chat,None)
            match = re.fullmatch(r'سکوت (\d{1,5}) (دقیقه|ساعت|روز)',text)
            if text=='پرونده' or match or (d['is_reply'] and text.startswith('سکوت ')):
                target=await resolvefromreply(client,d['event'].message) if d['is_reply'] else None
                if not target or target<=0:return 'روی پیام عضو پاسخ دهید.'
                key=str(target)
                if text=='پرونده':
                    count,warnings=get_user(chat,target)[:2]
                    flags=[label for k,label in (('silent_list','سکوت'),('black_list','لیست سیاه'),('exempt_list','معاف')) if key in g[k]]
                    return f'شناسه {target} • پیام {count} • اخطار {warnings}\n'+('، '.join(flags) or 'عادی')
                if not match:return 'روی پیام عضو بنویسید سکوت ۱۰ دقیقه'
                if target==BOTID or getranknum(target,d):return 'مدیر و ربات قابل سکوت نیستند.'
                duration=int(match[1])*{'دقیقه':60,'ساعت':3600,'روز':86400}[match[2]]
                if not 60<=duration<=2592000:return 'مدت مجاز از یک دقیقه تا ۳۰ روز است.'
                if key in g['silent_list'] and key not in g.get('silent_until',{}):return 'عضو در سکوت دائمی است.'
                g['silent_list'][key]=key
                g.setdefault('silent_until',{})[key]=now+duration
                community.log(g,uid,f'{text} برای {key}')
                return f'{text} برای {key} فعال شد.'
            if text.startswith('سکوت ') and re.search(r'\d+\s+(دقیقه|ساعت|روز|ثانیه)',text):
                return 'مدت نامعتبر یا پیام هدف مشخص نشده است.'
        return community.activity(g,uid,admin,premium,text,now)

    async def extras(d,cmd,premium):
        reply=await extra_text(d,cmd,premium)
        if reply is None:return False
        if reply:await send_message(d,reply,d['message_id'],metadata=False)
        return True

    async def free_group(DICS,msg,command,is_edit):
        # خروجی True یعنی پیام همین‌جا تمام شد؛ False یعنی دستور رایگان است و بخش اصلی اجرایش کند
        GROUP,TIP,chat_id,message_id,okicon = DICS['GROUP'],DICS['TIP'],DICS['chat_id'],DICS['message_id'],DICS['okicon']
        if TIP==0 and not int(DICS['LOCKS_KEYS'][8]) and community.link(msg):
            try:await client.delete_messages(chat_id,[message_id])
            except Exception as e:print('خطا در حذف پیام:',e)
            return True
        if is_edit or not command:return True
        if await extras(DICS,command,False):return True
        if TIP == 4 and command.startswith(FREE_CREATOR + ('سخنگو بی ادب ','سخنگو با ادب ')):return False
        if TIP >= 2 and command in FREE_TOGGLES:return False
        if command in FREE_COMMANDS or command=='گزارش' or (DICS['is_reply'] and command.startswith('گزارش ')):return False
        if command in ('راهنما سرگرمی','لیست دستورات سرگرمی'):return False
        if command in ('راهنما','لیست دستورات','اشتراک','ورژن','نسخه'):
            mess = tx(f"ربات آرنو {VERSION} | اشتراک گروه: رایگان",2) + '\n\n'
            mess += tx("راهنما پیو | خرید اشتراک | راهنما گروه | راهنما مدیریت اعضا")
            mess += tx("حذف خودکار لینک") + tx("جواب به کلمات ساده") + tx("خوشامدگویی")
            mess += tx("لقب، اصل، مقام و گزارش") + tx("تاس، سکه، عدد شانسی، جوک، چالش، فکت، فال، داستان، بیو و دانستنی")
            mess += tx("برای راهنمای بخش‌ها بنویسید: راهنما سرگرمی (رایگان) | راهنما مدیریت گروه | راهنما تنظیمات گروه | راهنما کامل")
            if TIP >= 2:mess += '\n' + ''.join(tx(f"{name} روشن | {name} خاموش",2) + '\n' for name in ('لینک','خوشامدگویی'))
            mess += '\n' + tx(f"قفل‌ها، بن و میوت، اخطار، ضد اسپم، تایمر، آمار و بقیه سرگرمی‌ها با اشتراک ویژه باز می‌شوند. {BUY_TEXT}",2)
            await send_message(DICS,mess,message_id,metadata=False)
        elif TIP >= 2 and (command in premium_commands or command.startswith(PREMIUM_PREFIXES) or command == 'تگ' or command.startswith(('راهنما ','لیست دستورات '))):
            await send_message(DICS,tx(f"این قابلیت مخصوص اشتراک ویژه است. {BUY_TEXT} {okicon}",2),message_id,metadata=False)
        else:await local_reply(DICS,command)

        return True

    async def charge_group(client,arg,chat_id,DICS,okicon,message_id,GROUP):
        if DICS['sender_id']!=CREATOR:return True
        arg = arg.removeprefix('گروه').strip()
        if not arg or arg == 'نمایش':
            timeout = GROUP.get('timeout',False)
            if timeout:
                now = utils.get_iran_timestamp()
                remaining = timeout - now
                if remaining <= 0:
                    GROUP['timeout'] = False
                    await send_message(DICS,tx(f"شارژ گروه تمام شده است. {okicon}",2),message_id)
                else:
                    await send_message(DICS,tx(f"{time_pass(remaining)} از شارژ گروه باقی مانده است. {okicon}",2),message_id)
            else:
                await send_message(DICS,tx(f"برای گروه شارژی تعیین نشده است. {okicon}",2),message_id)
            return True
        if arg == 'حذف' or arg == 'حذف شارژ' or arg == 'حذف شارژ گروه':
            if GROUP.get('timeout',False):
                await end_subscription(str(chat_id),GROUP)
                await send_message(DICS,tx(f"شارژ گروه با موفقیت حذف شد. {okicon}",2),message_id)
            else:
                await send_message(DICS,tx(f"برای گروه شارژی تعیین نشده است. {okicon}",2),message_id)
            return True
        try:add_days(GROUP,int(arg))
        except ValueError:
            await send_message(DICS,tx(f"تعداد روز باید بین 1 و {MAX_DAYS} باشد. {okicon}",2),message_id)
            return True
        mess = tx(f"اشتراک گروه تمدید شد: {plan_text(GROUP)}. {okicon}",2)
        await send_message(DICS,mess,message_id)
        return True

    async def add_member(client,arg,chat_id,DICS,okicon,message_id):
        tuids = await resolvetargets(client,arg)
        if not tuids:
            await send_message(DICS,tx(f"کاربر یافت نشد. {okicon}",2),message_id)
            return True
        done,skip = [],[]
        for tuid in tuids:
            try:
                peer = await client.get_input_entity(chat_id)
                if isinstance(peer,types.InputPeerChannel):
                    inp_channel = types.InputChannel(peer.channel_id,peer.access_hash)
                    inp_user = await client.get_input_entity(tuid)
                    inp_user = types.InputUser(inp_user.user_id,inp_user.access_hash)
                    await client(functions.channels.InviteToChannelRequest(inp_channel,[inp_user]))
                elif isinstance(peer,types.InputPeerChat):
                    inp_user = await client.get_input_entity(tuid)
                    inp_user = types.InputUser(inp_user.user_id,inp_user.access_hash)
                    await client(functions.messages.AddChatUserRequest(peer.chat_id,inp_user,0))
                fn = await getname(client,tuid)
                done.append((fn,tuid))
            except Exception as e:
                print(f'خطا در افزودن {tuid}:',e)
                skip.append(tuid)
        if done:
            names = [f'「 {fn} 」' for fn,_ in done]
            text = tx(f"کاربر {' و '.join(names)} به گروه اضافه شد. {okicon}",2)
            ents = await build_mention_entities(client,done,text,2)
            await send_message(DICS,text,message_id,entities=ents)
        if skip:await send_message(DICS,tx(f"{'، '.join([str(s) for s in skip])} قابل افزودن نیست. {okicon}",2),message_id)
        return True

    async def resolvefromreply(client,msg):
        try:
            rmsg = await msg.get_reply_message()
            if rmsg and rmsg.sender_id and rmsg.sender_id>0:
                return rmsg.sender_id
        except:pass
        return None

    async def resolvetargets(client,arg):
        ids = []
        for a in arg.split():
            a = a.strip()
            if not a:continue
            if a.startswith('@'):
                try:
                    ent = await client.get_entity(a[1:])
                    if ent and isinstance(ent,types.User):ids.append(ent.id)
                except:pass
            else:
                try:
                    uid = int(a)
                    ent = await client.get_entity(uid)
                    if ent and isinstance(ent,types.User):ids.append(ent.id)
                except:pass
        return list(dict.fromkeys(uid for uid in ids if uid>0))

    async def build_mention_entities(client,names_uids,text,base_offset):
        entities = []
        search_from = base_offset
        for fn,tuid in names_uids:
            if not fn or not tuid:continue
            pos = text.find(fn,search_from)
            if pos == -1:continue
            try:
                peer = await client.get_input_entity(tuid)
                inp_user = types.InputUser(peer.user_id,peer.access_hash)
                entities.append(types.InputMessageEntityMentionName(offset=pos,length=len(fn),user_id=inp_user))
            except:pass
            search_from = pos + len(fn)
        return entities if entities else None

    _mod = make_moderation_handlers(SimpleNamespace(client=client,USERS=USERS,GROUPS=GROUPS,tx=tx,send_message=send_message,getname=getname,build_mention_entities=build_mention_entities,ban_member=ban_member,set_rights=set_rights,is_protected=is_protected,get_user=get_user,reset_user=reset_user,charge_group=charge_group,leave_group=leave_group,BOTID=BOTID,CREATOR=CREATOR,CODER=CODER,types=types,get_user_period_stats=lambda *a:get_user_period_stats(*a)))
    promote_fulladmin = _mod['promote_fulladmin']
    promote_owner = _mod['promote_owner']
    demote_admin = _mod['demote_admin']
    w_leave_group = _mod['w_leave_group']
    w_delete_charge = _mod['w_delete_charge']
    w_promote_fulladmin = _mod['w_promote_fulladmin']
    w_promote_owner = _mod['w_promote_owner']
    w_demote_admin = _mod['w_demote_admin']
    w_clear_fulladmins = _mod['w_clear_fulladmins']
    w_clear_blacklist = _mod['w_clear_blacklist']
    w_clear_all_warnings = _mod['w_clear_all_warnings']
    w_show_charge = _mod['w_show_charge']
    w_ban_reply = _mod['w_ban_reply']
    w_pin_reply = _mod['w_pin_reply']
    w_promote_admin_reply = _mod['w_promote_admin_reply']
    w_demote_admin_reply = _mod['w_demote_admin_reply']
    w_silent_reply = _mod['w_silent_reply']
    w_exempt_reply = _mod['w_exempt_reply']
    w_kill_reply = _mod['w_kill_reply']
    w_warning_reply = _mod['w_warning_reply']
    w_status_reply = _mod['w_status_reply']
    w_unban_reply = _mod['w_unban_reply']
    w_remove_warning_reply = _mod['w_remove_warning_reply']
    w_remove_silent_reply = _mod['w_remove_silent_reply']
    w_remove_exempt_reply = _mod['w_remove_exempt_reply']
    w_remove_kill_reply = _mod['w_remove_kill_reply']
    w_message_length = _mod['w_message_length']
    w_message_infos = _mod['w_message_infos']
    w_set_nickname_reply = _mod['w_set_nickname_reply']
    w_set_info_reply = _mod['w_set_info_reply']
    w_remove_nickname_reply = _mod['w_remove_nickname_reply']
    w_remove_info_reply = _mod['w_remove_info_reply']
    w_set_rules_reply = _mod['w_set_rules_reply']
    w_set_banner_reply = _mod['w_set_banner_reply']
    _stats = make_stats_handlers(SimpleNamespace(client=client,USERS=USERS,send_message=send_message,getname=getname,build_mention_entities=build_mention_entities,tx=tx,utils=utils,CREATOR=CREATOR,CODER=CODER,time_pass=time_pass))
    getrank = _stats['getrank']
    getranknum = _stats['getranknum']
    get_group_period_stats = _stats['get_group_period_stats']
    get_user_period_stats = _stats['get_user_period_stats']
    get_display_name = _stats['get_display_name']
    w_status_me = _stats['w_status_me']
    w_dashboard = _stats['w_dashboard']
    w_list_lists = _stats['w_list_lists']
    w_status_gap = _stats['w_status_gap']
    w_status_users = _stats['w_status_users']
    w_status_all = _stats['w_status_all']
    w_reports = _stats['w_reports']
    w_status_group = _stats['w_status_group']
    async def w_reset_timer(DICS):
        GROUP = DICS['GROUP']
        okicon = DICS['okicon']
        message_id = DICS['message_id']
        GROUP['AUTOS'] = []
        await send_message(DICS,tx(f"لیست تایمر پاکسازی شد. {okicon}",2),message_id)
        return True

    async def w_reset_dashboard(DICS):
        GROUP = DICS['GROUP']
        okicon = DICS['okicon']
        message_id = DICS['message_id']
        TIP = DICS['TIP']
        SETTING_KEYS = DICS['SETTING_KEYS']
        isok = True
        if TIP <= 3 and int(SETTING_KEYS[16]) == 0:isok = False
        if isok:
            GROUP['setting'] = DEFAULT_SETTING
            await send_message(DICS,tx(f"داشبورد با موفقیت ریست شد. {okicon}",2),message_id)
        else:
            await send_message(DICS,tx(f"دسترسی تغییر این بخش را ندارید. {okicon}",2),message_id)
        return True

    async def w_reset_locks(DICS):
        GROUP = DICS['GROUP']
        okicon = DICS['okicon']
        message_id = DICS['message_id']
        TIP = DICS['TIP']
        SETTING_KEYS = DICS['SETTING_KEYS']
        isok = True
        if TIP <= 3 and int(SETTING_KEYS[18]) == 0:isok = False
        if isok:
            GROUP['locks'] = "1"*35
            await send_message(DICS,tx(f"قفل با موفقیت ریست شد. {okicon}",2),message_id)
        else:
            await send_message(DICS,tx(f"دسترسی تغییر این بخش را ندارید. {okicon}",2),message_id)
        return True

    async def w_reset_commands(DICS):
        GROUP = DICS['GROUP']
        okicon = DICS['okicon']
        message_id = DICS['message_id']
        TIP = DICS['TIP']
        SETTING_KEYS = DICS['SETTING_KEYS']
        isok = True
        if TIP <= 3 and int(SETTING_KEYS[17]) == 0:isok = False
        if isok:
            GROUP['keys'] = "1"*90
            await send_message(DICS,tx(f"دستورات با موفقیت ریست شد. {okicon}",2),message_id)
        else:
            await send_message(DICS,tx(f"دسترسی تغییر این بخش را ندارید. {okicon}",2),message_id)
        return True

    async def w_reset_rules(DICS):
        GROUP = DICS['GROUP']
        okicon = DICS['okicon']
        message_id = DICS['message_id']
        GROUP['rols'] = "◆ قوانین گپ به شرح زیر میباشد.\n\n» احترام به کاربران\n» احترام به عقاید و فرهنگ ها\n» ارسال نکردن تبلیغات\n» ممبر دزدی نکردن\n» اسپم و محتوای نامناسب ارسال نکردن"
        await send_message(DICS,tx(f"قوانین با موفقیت ریست شد. {okicon}",2),message_id)
        return True

    async def w_reset_bye(DICS):
        GROUP = DICS['GROUP']
        okicon = DICS['okicon']
        message_id = DICS['message_id']
        GROUP['bye'] = '✧'
        await send_message(DICS,tx(f"خدافظی با موفقیت ریست شد. {okicon}",2),message_id)
        return True

    async def w_reset_welcome(DICS):
        GROUP = DICS['GROUP']
        okicon = DICS['okicon']
        message_id = DICS['message_id']
        GROUP['welcome'] = "+ به گپ خوش آمدی عزیزم\n- بمونی برامون\n\n◆ - » #زمان\n◇ - » #تاریخ"
        await send_message(DICS,tx(f"خوشامدگویی با موفقیت ریست شد. {okicon}",2),message_id)
        return True

    async def w_reset_banner(DICS):
        GROUP = DICS['GROUP']
        okicon = DICS['okicon']
        message_id = DICS['message_id']
        GROUP['baner'] = ''
        await send_message(DICS,tx(f"بنر با موفقیت ریست شد. {okicon}",2),message_id)
        return True

    async def w_reset_symbol(DICS):
        GROUP = DICS['GROUP']
        okicon = DICS['okicon']
        message_id = DICS['message_id']
        GROUP['types']['ok'] = '✧'
        await send_message(DICS,tx(f"علامت با موفقیت ریست شد. {okicon}",2),message_id)
        return True

    async def w_reset_font(DICS):
        GROUP = DICS['GROUP']
        okicon = DICS['okicon']
        message_id = DICS['message_id']
        GROUP['types']['font'] = 'natual'
        await send_message(DICS,tx(f"فونت با موفقیت ریست شد. {okicon}",2),message_id)
        return True

    async def w_reset_keys(DICS):
        GROUP = DICS['GROUP']
        okicon = DICS['okicon']
        message_id = DICS['message_id']
        GROUP['main_keys'] = ['ربات']
        await send_message(DICS,tx(f"کلید با موفقیت ریست شد. {okicon}",2),message_id)
        return True
#
    async def w_reset_shape(DICS):
        GROUP = DICS['GROUP']
        okicon = DICS['okicon']
        message_id = DICS['message_id']
        GROUP['types']['type'] = 'natual'
        await send_message(DICS,tx(f"شکل با موفقیت ریست شد. {okicon}",2),message_id)
        return True

    async def w_list_fulladmins(DICS):
        GROUP = DICS['GROUP']
        message_id = DICS['message_id']
        mess = tx("لیست ویژه",4)
        empty = True
        mention_list = []
        base_offset = len(mess)
        for prs in GROUP['full_admins']:
            fn = GROUP['full_admins'][prs]
            mess += tx(f"کاربر {fn}")
            mention_list.append((fn,int(prs)))
            empty = False
        if empty:mess += tx("لیست مدیران ویژه خالی است.")
        ents = await build_mention_entities(client,mention_list,mess,base_offset) if mention_list else None
        await send_message(DICS,mess,message_id,entities=ents)
        return True

    async def w_list_silents(DICS):
        GROUP = DICS['GROUP']
        message_id = DICS['message_id']
        mess = tx("لیست سکوت",4)
        empty = True
        mention_list = []
        base_offset = len(mess)
        for prs in GROUP['silent_list']:
            fn = GROUP['silent_list'][prs]
            mess += tx(f"کاربر {fn}")
            mention_list.append((fn,int(prs)))
            empty = False
        if empty:mess += tx("لیست سکوت خالی است.")
        ents = await build_mention_entities(client,mention_list,mess,base_offset) if mention_list else None
        await send_message(DICS,mess,message_id,entities=ents)
        return True

    async def w_list_exempts(DICS):
        GROUP = DICS['GROUP']
        message_id = DICS['message_id']
        mess = tx("لیست معاف",4)
        empty = True
        mention_list = []
        base_offset = len(mess)
        for prs in GROUP['exempt_list']:
            fn = GROUP['exempt_list'][prs]
            mess += tx(f"کاربر {fn}")
            mention_list.append((fn,int(prs)))
            empty = False
        if empty:mess += tx("لیست معاف خالی است.")
        ents = await build_mention_entities(client,mention_list,mess,base_offset) if mention_list else None
        await send_message(DICS,mess,message_id,entities=ents)
        return True

    async def w_list_kills(DICS):
        GROUP = DICS['GROUP']
        message_id = DICS['message_id']
        mess = tx("لیست کیل",4)
        empty = True
        mention_list = []
        base_offset = len(mess)
        for prs in GROUP['black_list']:
            state = GROUP['black_list'][prs][1]
            name = GROUP['black_list'][prs][0]
            if state == 1:state = '◉'
            else:state = '◯'
            mess += tx(f"کاربر {name} -{state}")
            mention_list.append((name,int(prs)))
            empty = False
        if empty:mess += tx("لیست کیل خالی است.")
        ents = await build_mention_entities(client,mention_list,mess,base_offset) if mention_list else None
        await send_message(DICS,mess,message_id,entities=ents)
        return True

    async def w_list_keys(DICS):
        GROUP = DICS['GROUP']
        message_id = DICS['message_id']
        mess = tx("لیست کلید",4)
        empty = True
        for word in GROUP['main_keys']:
            mess += tx(f"کلمه {word}")
            empty = False
        if empty:mess += tx("لیست کلید خالی است.")
        await send_message(DICS,mess,message_id)
        return True

    def filter_word(word):
        result = ''
        for i,ch in enumerate(word):
            result += ch + 'ـ' * 1
            if i < len(word)-1:
                result += '/'
        return result

    async def w_list_filters(DICS):
        GROUP = DICS['GROUP']
        message_id = DICS['message_id']
        mess = tx("لیست فیلتر",4)
        words = list(GROUP['filterlist'])
        if not words:
            mess += tx("لیست فیلتر خالی است.")
        else:
            for word in words:
                mess += tx(f"{filter_word(word)}")
        await send_message(DICS,mess,message_id)
        return True

    async def w_list_metadata(DICS):
        message_id = DICS['message_id']
        mess = tx("لیست متادیتا",4)
        mess += tx("۱&متن تکی&۱")
        mess += tx("۲&متن برجسته&۲")
        mess += tx("۳&متن کج شده&۳")
        mess += tx("۴&متن خط خورده&۴")
        mess += tx("۵&متن زیر خط&۵")
        mess += tx("۶&متن لینک دار&۶(لینک)")
        mess += tx("۷&متن اسپویلر&۷")
        await send_message(DICS,mess,message_id,metadata=False)
        return True

    async def w_list_admins(DICS):
        GROUP = DICS['GROUP']
        message_id = DICS['message_id']
        mess = tx("لیست ادمین",4)
        empty = True
        mention_list = []
        base_offset = len(mess)
        for prs in GROUP['admins']:
            fn = GROUP['admins'][prs]
            mess += tx(f"کاربر {fn}")
            mention_list.append((fn,int(prs)))
            empty = False
        if empty:mess += tx("لیست ادمین ها خالی است.")
        ents = await build_mention_entities(client,mention_list,mess,base_offset) if mention_list else None
        await send_message(DICS,mess,message_id,entities=ents)
        return True

    async def w_list_locks(DICS):
        GROUP = DICS['GROUP']
        message_id = DICS['message_id']
        LOCKS_KEYS = DICS['LOCKS_KEYS']
        mess = tx("لیست قفل",4)
        locks_warning = list(GROUP['locks_warning'])
        locks_warning_show = list(GROUP['locks_warning_show'])
        locks_ban = list(GROUP['locks_ban'])
        for lock in Listlocks:
            key = Listlocks[lock]
            res = ''
            if int(LOCKS_KEYS[key]) == 0:
                ison = ''
                isshow = ''
                if locks_ban[key] == '0':ison = '◆'
                if locks_warning_show[key] == '0':isshow = '◇'
                res = f"「 {locks_warning[key]} 」 {ison}{isshow}"
            mess += tx(f"{lock} {res}")
        await send_message(DICS,mess,message_id)
        return True

    async def w_list_joining(DICS):
        GROUP = DICS['GROUP']
        message_id = DICS['message_id']
        mess = tx("لیست جوین اجباری",4)
        channels = GROUP['channels']
        if len(channels) == 0:
            mess += tx("لیست جوین اجباری خالی است.")
        else:
            for channel in channels:
                mess += tx(channel)
        await send_message(DICS,mess,message_id)
        return True

    async def w_recheck_joining(DICS):
        message_id = DICS['message_id']
        okicon = DICS['okicon']
        chat_id = DICS['chat_id']
        checkjoins[chat_id] = {}
        await send_message(DICS,tx(f"جوین اجباری مجدد بررسی میشود. {okicon}",2),message_id)
        return True

    member_cache = {}
    tag_pending = {}

    async def is_member(channel_id,uid):
        try:
            await client(functions.channels.GetParticipantRequest(channel_id,uid))
            return True
        except errors.UserNotParticipantError:return False
        except errors.RPCError as e:
            if 'NOT_SUPPORTED' not in str(e):raise
        # سرور سروش وضعیت یک کاربر دیگر را نمی‌دهد؛ لیست اعضا گرفته و کوتاه‌مدت نگه داشته می‌شود
        checked,ids,total = member_cache.get(channel_id,(-60,set(),0))
        if uid not in ids and time.monotonic() - checked >= 30:
            members = await client.get_participants(channel_id,limit=10000,filter=types.ChannelParticipantsRecent())
            ids,total = {m.id for m in members},members.total
            member_cache[channel_id] = (time.monotonic(),ids,total)
        if uid not in ids and len(ids) < total:raise RuntimeError('لیست اعضا کامل نیست')
        return uid in ids

    async def check_joining(client,chat_id,sender_id,channels,okicon,inpv=False):
        state = checkjoins.setdefault(chat_id,{}).setdefault(sender_id,{'num':0,'chs':[]})
        links = []
        for channel_name,channel_id in channels.items():
            if channel_name in state['chs']:continue
            try:
                if not await is_member(channel_id,sender_id):
                    links.append(channel_name)
                    continue
            except Exception as e:
                # ربات در کانال ادمین نیست یا کانال در دسترس نیست؛ کاربر نباید قفل شود
                print(f'بررسی عضویت {channel_name} ممکن نشد:',e)
                continue
            state['chs'].append(channel_name)
        if not links:return True
        if state['num'] == len(links) and not inpv:return False
        state['num'] = len(links)
        if inpv:mess = tx(f"برای ادمین شدن لطفا عضو کانال/گروه های زیر شوید و سپس کد را ارسال کنید {okicon}",2) + '\n'
        else:mess = tx(f"برای استفاده از ربات در کانال/گروه های زیر عضو شوید. {okicon}",2) + '\n'
        for link in links:mess += tx(link)
        return mess

    async def w_list_notes(DICS):
        GROUP = DICS['GROUP']
        message_id = DICS['message_id']
        mess = tx("لیست یادداشت",4)
        now = jdatetime.datetime.fromtimestamp(utils.get_iran_timestamp())
        mess += tx(f"تاریخ : {now.strftime('%H:%M:%S')} ⌯ {now.weekday()} ⌯ {now.year}-{now.month}-{now.day}",2)
        mess += '\n─┅━━━━━━━┅─\n'
        rems = GROUP['remmember']
        if len(rems) == 0:
            mess += tx("لیست یادداشت خالی است.")
        else:
            m = 0
            for rem in rems:
                rem_text = rem['text']
                rem_date = rem['date']
                rem_dt = jdatetime.datetime.fromtimestamp(rem_date)
                time_pass_val = utils.get_iran_timestamp() - rem_date
                str_time_pass = time_pass(time_pass_val)
                mess += tx(f"کد「{m}」⌯ {str_time_pass} پیش")
                mess += tx(f"{rem_dt.strftime('%H:%M:%S')} ⌯ {rem_dt.weekday()} ⌯ {rem_dt.year}-{rem_dt.month}-{rem_dt.day}")
                mess += tx(rem_text)
                mess += '\n'
                m += 1
        await send_message(DICS,mess,message_id)
        return True

    async def w_list_timer(DICS):
        GROUP = DICS['GROUP']
        message_id = DICS['message_id']
        mess = tx("لیست تایمر",4)
        empty = True
        m = 0
        for step in GROUP['AUTOS']:
            empty = False
            mess += tx(f"کد「{m}」")
            if 'is_loop' in step and not step['is_loop']:
                loop_mung = step['loop_mung']
                loop_mung_use = step['loop_mung_use']
                is_loop = f' ⌯ {loop_mung_use} ⇐ {loop_mung}'
            else:
                is_loop = ' ⌯ ↻'
            if step['TYPE'] == 'intime':
                hour = str(step['INTIME']['hour'])
                minute = str(step['INTIME']['minute'])
                mess += tx(f"تایمر : {hour}:{minute} {is_loop}")
            elif step['TYPE'] == 'pertime':
                per = int(step['PERTIME']['per'])
                mess += tx(f"تایمر : {time_pass(per)} {is_loop}")
            coms = ''
            first_cmd = True
            for com in step['COMMANDS']:
                if first_cmd:
                    first_cmd = False
                    coms += com
                    continue
                coms += f" > {com}"
            mess += tx(f"دستورات : {coms}\n")
            m += 1
        if empty:mess += tx("تایمری تنظیم نشده است.")
        await send_message(DICS,mess,message_id)
        return True

    async def fetch_admins(chat_id,GROUP):
        admins = {}
        async for user in client.iter_participants(chat_id,filter=types.ChannelParticipantsAdmins()):
            if user.id in (BOTID,CREATOR,CODER,GROUP['owner']) or str(user.id) in GROUP['full_admins']:continue
            admins[str(user.id)] = user.first_name or user.last_name or 'بدون نام'
        return admins

    async def w_update_admins(DICS):
        chat_id = DICS['chat_id']
        GROUP = DICS['GROUP']
        okicon = DICS['okicon']
        message_id = DICS['message_id']
        await send_message(DICS,tx(f"در حال اپدیت... {okicon}",2),message_id)
        try:GROUP['admins'] = await fetch_admins(chat_id,GROUP)
        except Exception as e:
            print('خطا در دریافت ادمین ها:',e)
            await send_message(DICS,tx(f"دریافت لیست ادمین ناموفق بود؛ لیست قبلی حفظ شد. {okicon}",2),message_id)
            return True
        count = len(GROUP['admins'])
        if count == 0:
            await send_message(DICS,tx(f"لیست ادمین خالی است. {okicon}",2),message_id)
        else:
            await send_message(DICS,tx(f"لیست ادمین با موفقیت اپدیت شد. {okicon}\nتعداد ادمین ها : {count}",2),message_id)
        return True

    async def w_delete_managing_msgs(DICS):
        chat_id = DICS['chat_id']
        okicon = DICS['okicon']
        message_id = DICS['message_id']
        gid = str(chat_id)
        if Stms.get(gid):
            try:await client.delete_messages(chat_id,Stms[gid])
            except Exception as e:print('خطا در حذف پیام:',e)
            Stms[gid] = []
        await send_message(DICS,tx(f"پیام های مدیریتی حذف شد. {okicon}",2),message_id)
        return True

    async def w_delete_robot_msgs(DICS):
        chat_id = DICS['chat_id']
        okicon = DICS['okicon']
        message_id = DICS['message_id']
        gid = str(chat_id)
        if gid in Arms and len(Arms[gid]) > 0:
            try:
                await client.delete_messages(chat_id,Arms[gid])
            except:pass
            Arms[gid] = []
        await send_message(DICS,tx(f"پیام های ربات حذف شد. {okicon}",2),message_id)
        return True

    async def w_update_group(DICS):
        chat_id = DICS['chat_id']
        GROUP = DICS['GROUP']
        okicon = DICS['okicon']
        message_id = DICS['message_id']
        try:
            chat_entity = await client.get_entity(chat_id)
            if chat_entity:
                title = getattr(chat_entity,'title',None) or getattr(chat_entity,'first_name',None) or GROUP['name']
                GROUP['name'] = title
        except:pass
        await send_message(DICS,tx(f"اطلاعات گروه با موفقیت اپدیت شد. {okicon}",2),message_id)
        return True

    async def w_open_locks(DICS):
        GROUP = DICS['GROUP']
        okicon = DICS['okicon']
        message_id = DICS['message_id']
        TIP = DICS['TIP']
        SETTING_KEYS = DICS['SETTING_KEYS']
        isok = True
        if TIP <= 3 and int(SETTING_KEYS[18]) == 0:isok = False
        if isok:
            GROUP['locks'] = "1"*35
            await send_message(DICS,tx(f"قفل ها با موفقیت باز شد. {okicon}",2),message_id)
        else:
            await send_message(DICS,tx(f"دسترسی تغییر این بخش را ندارید. {okicon}",2),message_id)
        return True

    async def w_close_locks(DICS):
        GROUP = DICS['GROUP']
        okicon = DICS['okicon']
        message_id = DICS['message_id']
        TIP = DICS['TIP']
        SETTING_KEYS = DICS['SETTING_KEYS']
        isok = True
        if TIP <= 3 and int(SETTING_KEYS[18]) == 0:isok = False
        if isok:
            GROUP['locks'] = "0"*35
            await send_message(DICS,tx(f"قفل ها با موفقیت بسته شد. {okicon}",2),message_id)
        else:
            await send_message(DICS,tx(f"دسترسی تغییر این بخش را ندارید. {okicon}",2),message_id)
        return True

    async def w_open_commands(DICS):
        GROUP = DICS['GROUP']
        okicon = DICS['okicon']
        message_id = DICS['message_id']
        TIP = DICS['TIP']
        SETTING_KEYS = DICS['SETTING_KEYS']
        isok = True
        if TIP <= 3 and int(SETTING_KEYS[17]) == 0:isok = False
        if isok:
            GROUP['keys'] = "1"*90
            await send_message(DICS,tx(f"دستورات با موفقیت باز شد. {okicon}",2),message_id)
        else:
            await send_message(DICS,tx(f"دسترسی تغییر این بخش را ندارید. {okicon}",2),message_id)
        return True

    async def w_close_commands(DICS):
        GROUP = DICS['GROUP']
        okicon = DICS['okicon']
        message_id = DICS['message_id']
        TIP = DICS['TIP']
        SETTING_KEYS = DICS['SETTING_KEYS']
        isok = True
        if TIP <= 3 and int(SETTING_KEYS[17]) == 0:isok = False
        if isok:
            GROUP['keys'] = "0"*90
            await send_message(DICS,tx(f"دستورات با موفقیت بسته شد. {okicon}",2),message_id)
        else:
            await send_message(DICS,tx(f"دسترسی تغییر این بخش را ندارید. {okicon}",2),message_id)
        return True

    async def w_open_dashboard(DICS):
        GROUP = DICS['GROUP']
        okicon = DICS['okicon']
        message_id = DICS['message_id']
        TIP = DICS['TIP']
        SETTING_KEYS = DICS['SETTING_KEYS']
        isok = True
        if TIP <= 3 and int(SETTING_KEYS[16]) == 0:isok = False
        if isok:
            GROUP['setting'] = DEFAULT_SETTING
            await send_message(DICS,tx(f"داشبورد با موفقیت باز شد. {okicon}",2),message_id)
        else:
            await send_message(DICS,tx(f"دسترسی تغییر این بخش را ندارید. {okicon}",2),message_id)
        return True

    async def w_close_dashboard(DICS):
        GROUP = DICS['GROUP']
        okicon = DICS['okicon']
        message_id = DICS['message_id']
        TIP = DICS['TIP']
        SETTING_KEYS = DICS['SETTING_KEYS']
        isok = True
        if TIP <= 3 and int(SETTING_KEYS[16]) == 0:isok = False
        if isok:
            GROUP['setting'] = "0"*35
            await send_message(DICS,tx(f"داشبورد با موفقیت بسته شد. {okicon}",2),message_id)
        else:
            await send_message(DICS,tx(f"دسترسی تغییر این بخش را ندارید. {okicon}",2),message_id)
        return True

    async def w_delete_symbol(DICS):
        GROUP = DICS['GROUP']
        okicon = DICS['okicon']
        message_id = DICS['message_id']
        GROUP['types']['ok'] = '✧'
        await send_message(DICS,tx(f"علامت با موفقیت حذف شد. {okicon}",2),message_id)
        return True

    async def w_dice(DICS):
        message_id = DICS['message_id']
        result = random.randint(1,6)
        if result == 1:mess = "⬤"
        elif result == 2:mess = "⬤ ⬤"
        elif result == 3:mess = "⬤ ⬤\n  ⬤"
        elif result == 4:mess = "⬤ ⬤\n⬤ ⬤"
        elif result == 5:mess = "⬤ ⬤\n  ⬤\n⬤ ⬤"
        else:mess = "⬤ ⬤\n⬤ ⬤\n⬤ ⬤"
        await send_message(DICS,mess,message_id)
        return True

    async def w_info_me(DICS):
        chat_id = DICS['chat_id']
        message_id = DICS['message_id']
        sender_id = DICS['sender_id']
        ckey = str(chat_id)
        rank = getrank(sender_id,DICS)
        mess = tx(f"مقام 「 {rank} 」",4)
        if ckey in USERS and str(sender_id) in USERS[ckey]:
            udata = USERS[ckey][str(sender_id)]
            nickname = udata[2] or 'بدون لقب'
            infouser = udata[3] or 'ناشناس'
            countms = udata[0]
            countwr = udata[1]
            mess += tx(f"لقب : {nickname}")
            mess += tx(f"اصل : {infouser}")
            mess += tx(f"تعداد پیام : {countms}")
            mess += tx(f"تعداد اخطار : {countwr}")
            daily_count,weekly_count,monthly_count = get_user_period_stats(ckey,str(sender_id))
            mess += tx(f"پیام امروز : {daily_count}")
            mess += tx(f"پیام این هفته : {weekly_count}")
            mess += tx(f"پیام این ماه : {monthly_count}")
        await send_message(DICS,mess,message_id)
        return True

    async def w_link(DICS):
        GROUP = DICS['GROUP']
        okicon = DICS['okicon']
        message_id = DICS['message_id']
        event = DICS.get('event',None)
        mess = tx(f"دریافت لینک دعوت ناموفق بود ⌫ {okicon}",2)
        try:
            info = await utils.get_group_info(client,event)
            if info and info.get('raw',None):
                full_chat = getattr(info['raw'],'full_chat',None)
                if full_chat:
                    exported = getattr(full_chat,'exported_invite',None)
                    if exported:
                        link = getattr(exported,'link',None)
                        if link:
                            mess = tx(f"لینک دعوت گپ 「 {GROUP['name']} 」 : ",2) + link
        except Exception as e:print(e);pass
        await send_message(DICS,mess,message_id)
        return True

    async def w_date(DICS):
        message_id = DICS['message_id']
        okicon = DICS['okicon']
        mess = tx("تاریخ",4)
        try:
            now = jdatetime.datetime.fromtimestamp(utils.get_iran_timestamp())
            days = {0:'شنبه',1:'یکشنبه',2:'دوشنبه',3:'سه‌شنبه',4:'چهارشنبه',5:'پنج‌شنبه',6:'جمعه'}
            mess += tx(f"تاریخ شمسی : {now.year}-{now.month}-{now.day}")
            mess += tx(f"روز : {days[now.weekday()]}")
            mess += tx(f"ساعت : {now.strftime('%H:%M:%S')}")
        except:
            mess = tx(f"دریافت تاریخ ناموفق بود. {okicon}",2)
        await send_message(DICS,mess,message_id)
        return True

    async def w_clock(DICS):
        message_id = DICS['message_id']
        okicon = DICS['okicon']
        now = jdatetime.datetime.fromtimestamp(utils.get_iran_timestamp())
        days = {0:'شنبه',1:'یکشنبه',2:'دوشنبه',3:'سه‌شنبه',4:'چهارشنبه',5:'پنج‌شنبه',6:'جمعه'}
        mess = tx(f"ساعت : {now.strftime('%H:%M:%S')} ⌯ {days[now.weekday()]} {okicon}",2)
        await send_message(DICS,mess,message_id)
        return True

    async def w_owner_mention(DICS):
        chat_id = DICS['chat_id']
        message_id = DICS['message_id']
        OWNER = DICS['OWNER']
        ckey = str(chat_id)
        nickname = 'بدون نام'
        if ckey in USERS and str(OWNER) in USERS[ckey]:
            nickname = USERS[ckey][str(OWNER)][2] or 'بدون نام'
        mess = tx(f"مالک گروه : {nickname}",2)
        ents = await build_mention_entities(client,[(nickname,int(OWNER))],mess,0) if nickname != 'بدون نام' else None
        await send_message(DICS,mess,message_id,entities=ents)
        return True

    async def w_chat_id(DICS):
        chat_id = DICS['chat_id']
        message_id = DICS['message_id']
        mess = tx(f"ایدی عددی گروه : {str(chat_id)}",2)
        await send_message(DICS,mess,message_id)
        return True

    async def w_coin(DICS):
        message_id = DICS['message_id']
        if random.randint(1,2) == 1:mess = "⦿ شیر ⦿"
        else:mess = "⊝ خط ⊝"
        await send_message(DICS,mess,message_id)
        return True

    async def w_joke(DICS):
        message_id = DICS['message_id']
        okicon = DICS['okicon']
        mess = tx(f"دریافت ناموفق بود ⌫ {okicon}",2)
        content = await get_fun_api('جوک')
        if content:mess = tx("جوک",4) + tx(content,2)
        await send_message(DICS,mess,message_id)
        return True

    async def w_challenge(DICS):
        message_id = DICS['message_id']
        okicon = DICS['okicon']
        mess = tx(f"دریافت ناموفق بود ⌫ {okicon}",2)
        content = await get_fun_api('چالش')
        if content:mess = tx("چالش",4) + tx(content,2)
        await send_message(DICS,mess,message_id)
        return True

    async def w_bio(DICS):
        message_id = DICS['message_id']
        okicon = DICS['okicon']
        mess = tx(f"دریافت ناموفق بود ⌫ {okicon}",2)
        content = await get_fun_api('بیو')
        if content:mess = tx("بیو",4) + tx(content,2)
        await send_message(DICS,mess,message_id)
        return True

    async def w_fact(DICS):
        message_id = DICS['message_id']
        okicon = DICS['okicon']
        mess = tx(f"دریافت ناموفق بود ⌫ {okicon}",2)
        content = await get_fun_api('فکت')
        if content:mess = tx("فکت",4) + tx(content,2)
        await send_message(DICS,mess,message_id)
        return True

    async def w_confession(DICS):
        message_id = DICS['message_id']
        okicon = DICS['okicon']
        mess = tx(f"دریافت ناموفق بود ⌫ {okicon}",2)
        content = await get_fun_api('دعا')
        if content:mess = tx("اعتراف",4) + tx(content,2)
        await send_message(DICS,mess,message_id)
        return True

    async def w_trivia(DICS):
        message_id = DICS['message_id']
        okicon = DICS['okicon']
        mess = tx(f"دریافت ناموفق بود ⌫ {okicon}",2)
        content = await get_fun_api('دانستنی')
        if content:mess = tx("دانستنی",4) + tx(content,2)
        await send_message(DICS,mess,message_id)
        return True

    async def w_story(DICS):
        message_id = DICS['message_id']
        okicon = DICS['okicon']
        mess = tx(f"دریافت ناموفق بود ⌫ {okicon}",2)
        content = await get_fun_api('داستان')
        if content:mess = tx("داستان",4) + tx(content,2)
        await send_message(DICS,mess,message_id)
        return True

    async def w_text(DICS):
        message_id = DICS['message_id']
        okicon = DICS['okicon']
        mess = tx(f"دریافت ناموفق بود ⌫ {okicon}",2)
        content = await get_fun_api('تکست')
        if content:mess = tx("تکست",4) + tx(content,2)
        await send_message(DICS,mess,message_id)
        return True

    async def w_gang(DICS):
        message_id = DICS['message_id']
        okicon = DICS['okicon']
        mess = tx(f"دریافت ناموفق بود ⌫ {okicon}",2)
        content = await get_fun_api('چیستان')
        if content:mess = tx("گنگ",4) + tx(content,2)
        await send_message(DICS,mess,message_id)
        return True

    async def w_motivation(DICS):
        message_id = DICS['message_id']
        okicon = DICS['okicon']
        mess = tx(f"دریافت ناموفق بود ⌫ {okicon}",2)
        content = await get_fun_api('انگیزشی')
        if content:mess = tx("انگیزشی",4) + tx(content,2)
        await send_message(DICS,mess,message_id)
        return True

    async def w_zekr(DICS):
        message_id = DICS['message_id']
        okicon = DICS['okicon']
        mess = tx(f"دریافت ناموفق بود ⌫ {okicon}",2)
        content = await get_fun_api('دعا')
        if content:mess = tx("ذکر",4) + tx(content,2)
        await send_message(DICS,mess,message_id)
        return True

    async def w_fal(DICS):
        message_id = DICS['message_id']
        okicon = DICS['okicon']
        mess = tx(f"دریافت ناموفق بود ⌫ {okicon}",2)
        content = await get_fun_api('فال')
        if content:mess = tx("فال",4) + tx(content,2)
        await send_message(DICS,mess,message_id)
        return True

    async def w_nickname_me(DICS):
        chat_id = DICS['chat_id']
        message_id = DICS['message_id']
        sender_id = DICS['sender_id']
        ckey = str(chat_id)
        nickname = 'بدون لقب'
        if ckey in USERS and str(sender_id) in USERS[ckey]:
            nickname = USERS[ckey][str(sender_id)][2] or 'بدون لقب'
        await send_message(DICS,tx(f"لقبت : {nickname}"),message_id)
        return True

    async def w_asl_me(DICS):
        chat_id = DICS['chat_id']
        message_id = DICS['message_id']
        sender_id = DICS['sender_id']
        ckey = str(chat_id)
        infouser = 'بدون اصل'
        if ckey in USERS and str(sender_id) in USERS[ckey]:
            infouser = USERS[ckey][str(sender_id)][3] or 'بدون اصل'
        await send_message(DICS,tx(f"اصلت : {infouser}"),message_id)
        return True

    async def w_rank_me(DICS):
        message_id = DICS['message_id']
        sender_id = DICS['sender_id']
        rank = getrank(sender_id,DICS)
        await send_message(DICS,tx(f"مقامت : {rank}"),message_id)
        return True

    async def w_id_me(DICS):
        message_id = DICS['message_id']
        sender_id = DICS['sender_id']
        await send_message(DICS,tx(f"ایدی عددیت : {sender_id}",2),message_id)
        return True

    async def w_welcome_show(DICS):
        GROUP = DICS['GROUP']
        message_id = DICS['message_id']
        okicon = DICS['okicon']
        welcome = GROUP.get('welcome','')
        if not welcome:welcome = tx(f"پیام خوشامد ثبت نشده. {okicon}",2)
        await send_message(DICS,format_msg(welcome,GROUP),message_id)
        return True

    async def w_bye_show(DICS):
        GROUP = DICS['GROUP']
        message_id = DICS['message_id']
        okicon = DICS['okicon']
        bye = GROUP.get('bye','')
        if not bye:bye = tx(f"پیام خدافظی ثبت نشده. {okicon}",2)
        await send_message(DICS,format_msg(bye,GROUP),message_id)
        return True

    async def w_banner_show(DICS):
        GROUP = DICS['GROUP']
        chat_id = DICS['chat_id']
        message_id = DICS['message_id']
        okicon = DICS['okicon']
        banner = GROUP.get('baner','')
        # روش کتابخانه برای کپی بدون آپلود دوباره و بدون هدر فوروارد: send_message با خود پیام اصلی
        src_id = GROUP.get('baner_msg')
        if src_id:
            try:
                orig = await client.get_messages(chat_id,ids=src_id)
                if orig:
                    await client.send_message(chat_id,orig,reply_to=message_id,parse_mode=None)
                    return True
            except Exception as e:
                print('خطا در کپی پیام بنر:',e)
        photo_data = GROUP.get('baner_photo')
        if photo_data:
            try:
                photo = types.Photo(id=photo_data['id'],access_hash=photo_data['access_hash'],file_reference=base64.b64decode(photo_data.get('file_reference','')),date=None,sizes=[],dc_id=photo_data.get('dc_id',1))
                clean = re.sub(r'https?://\S+|www\.\S+|@\w+','',banner or '')
                await client.send_file(chat_id,photo,caption=clean or None,reply_to=message_id,force_document=False)
                return True
            except Exception as e:
                print('خطا در ارسال عکس بنر:',e)
        if not banner:
            await send_message(DICS,tx(f"بنری ثبت نشده است. {okicon}",2),message_id)
        else:
            clean = re.sub(r'https?://\S+|www\.\S+|@\w+','',banner)
            await send_message(DICS,clean,message_id)
        return True

    async def w_rules_show(DICS):
        GROUP = DICS['GROUP']
        message_id = DICS['message_id']
        okicon = DICS['okicon']
        rules = GROUP.get('rols','')
        if not rules:rules = tx(f"قوانینی ثبت نشده. {okicon}",2)
        await send_message(DICS,format_msg(rules,GROUP),message_id)
        return True

    async def w_limits_show(DICS):
        GROUP = DICS['GROUP']
        message_id = DICS['message_id']
        LOCKS_KEYS = DICS['LOCKS_KEYS']
        ORD_KEYS = DICS['ORD_KEYS']
        mess = tx("محدودیت",4)
        mess += tx("ارسال موارد زیر ممنوع است.",2)
        locks_warning = list(GROUP['locks_warning'])
        locks_warning_show = list(GROUP['locks_warning_show'])
        locks_ban = list(GROUP['locks_ban'])
        for lock in Listlocks:
            key = Listlocks[lock]
            if int(LOCKS_KEYS[key]) == 0:
                ison = ''
                isshow = ''
                if locks_ban[key] == '0':ison = '◆'
                if locks_warning_show[key] == '0':isshow = '◇'
                mess += tx(f"{lock} 「 {locks_warning[key]} 」 {ison}{isshow}")
        mess += '\n'
        mess += tx(f"تعداد اخطار : {GROUP['warnning']}",2)
        mess += tx("دستورات زیر خاموش است.",2)
        empty = True
        for cmd in Listkeys:
            key_idx = int(Listkeys[cmd])
            if key_idx < len(ORD_KEYS) and int(ORD_KEYS[key_idx]) == 0:
                empty = False
                mess += tx(cmd)
        if empty:mess += tx("هیچ دستوری خاموش نیست")
        await send_message(DICS,mess,message_id)
        return True

    async def w_maker_mention(DICS):
        chat_id = DICS['chat_id']
        message_id = DICS['message_id']
        OWNER = DICS['OWNER']
        ckey = str(chat_id)
        nickname = 'بدون نام'
        if ckey in USERS and str(OWNER) in USERS[ckey]:
            nickname = USERS[ckey][str(OWNER)][2] or 'بدون نام'
        mess = tx(f"سازنده گروه : {nickname}",2)
        ents = await build_mention_entities(client,[(nickname,int(OWNER))],mess,0) if nickname != 'بدون نام' else None
        await send_message(DICS,mess,message_id,entities=ents)
        return True

    async def w_random_number(DICS):
        message_id = DICS['message_id']
        await send_message(DICS,tx(f"عدد شانسی : {random.randint(1,1000)}"),message_id)
        return True

    async def w_msg_count_me(DICS):
        chat_id = DICS['chat_id']
        message_id = DICS['message_id']
        sender_id = DICS['sender_id']
        ckey = str(chat_id)
        count = 0
        if ckey in USERS and str(sender_id) in USERS[ckey]:
            count = USERS[ckey][str(sender_id)][0]
        daily_count,weekly_count,monthly_count = get_user_period_stats(ckey,str(sender_id))
        mess = tx(f"تعداد پیامت : {count}",2)
        mess += tx(f"پیام امروز : {daily_count}")
        mess += tx(f"پیام این هفته : {weekly_count}")
        mess += tx(f"پیام این ماه : {monthly_count}")
        await send_message(DICS,mess,message_id)
        return True

    async def w_warn_count_me(DICS):
        chat_id = DICS['chat_id']
        message_id = DICS['message_id']
        sender_id = DICS['sender_id']
        ckey = str(chat_id)
        count = 0
        if ckey in USERS and str(sender_id) in USERS[ckey]:
            count = USERS[ckey][str(sender_id)][1]
        await send_message(DICS,tx(f"تعداد اخطارت : {count}"),message_id)
        return True

    async def w_pnp(DICS):
        message_id = DICS['message_id']
        okicon = DICS['okicon']
        mess = tx(f"دریافت ناموفق بود ⌫ {okicon}",2)
        content = await get_fun_api('پ ن پ')
        if content:mess = tx("پ ن پ",4) + tx(content,2)
        await send_message(DICS,mess,message_id)
        return True

    async def w_currency(DICS):
        message_id = DICS['message_id']
        okicon = DICS['okicon']
        mess = tx(f"دریافت ناموفق بود ⌫ {okicon}",2)
        try:
            data = (await asyncio.to_thread(requests.get,"https://haji-api.ir/exchange-rate/",timeout=30)).json()
            if data.get('ok'):
                results = data['Results']
                body = ''
                for info in results:
                    rate = results[info].get('Average','')
                    if info in RATES:body += tx(f"{RATES[info]} : {rate}",2)
                if body:mess = tx("نرخ ارز",4) + body
        except:pass
        await send_message(DICS,mess,message_id)
        return True

    async def w_precision(DICS):
        message_id = DICS['message_id']
        okicon = DICS['okicon']
        mess = tx(f"دریافت ناموفق بود ⌫ {okicon}",2)
        content = await get_fun_api('دقت')
        if content:mess = tx("دقت",4) + tx(content,2)
        await send_message(DICS,mess,message_id)
        return True

    async def w_rights(DICS):
        message_id = DICS['message_id']
        okicon = DICS['okicon']
        mess = tx(f"دریافت ناموفق بود ⌫ {okicon}",2)
        content = await get_fun_api('خطبه')
        if content:mess = tx("خطبه",4) + tx(content,2)
        await send_message(DICS,mess,message_id)
        return True

    async def w_proxy(DICS):
        message_id = DICS['message_id']
        okicon = DICS['okicon']
        mess = tx(f"دریافت ناموفق بود ⌫ {okicon}",2)
        try:
            data = (await asyncio.to_thread(requests.get,"https://api-free.ir/api/proxy.php",timeout=30)).json()
            if data.get('ok'):
                body = ''
                count = 0
                for url in data['result']:
                    if count > 20:break
                    body += f"{url}\n"
                    count += 1
                if body:mess = tx("پروکسی",4) + body
        except:pass
        await send_message(DICS,mess,message_id)
        return True

    async def w_send_image(DICS,url,filename_prefix):
        chat_id = DICS['chat_id']
        message_id = DICS['message_id']
        try:
            response = (await asyncio.to_thread(requests.get,url,timeout=30))
            name_file = f"{filename_prefix}_{str(utils.get_iran_timestamp())}.png"
            with open(name_file,"wb") as file:file.write(response.content)
            try:
                await client.send_file(chat_id,name_file,reply_to=message_id)
            except:pass
            os.remove(name_file)
        except:pass
        return True

    async def w_profile(DICS):
        try:
            url = ((await asyncio.to_thread(requests.get,"https://api-free.ir/api/prof.php",timeout=30)).json())['result'][0]
            await w_send_image(DICS,url,'prof')
        except:pass
        return True

    async def w_background(DICS):
        try:
            url = random.choice(((await asyncio.to_thread(requests.get,"https://api-free.ir/api/background.php",timeout=30)).json())['result'])
            await w_send_image(DICS,url,'bg')
        except:pass
        return True

    async def w_photography(DICS):
        message_id = DICS['message_id']
        try:
            response = (await asyncio.to_thread(requests.get,"http://haji-api.ir/photography/",timeout=30))
            name_file = f"photo_{str(utils.get_iran_timestamp())}.png"
            with open(name_file,"wb") as file:file.write(response.content)
            try:
                await client.send_file(DICS['chat_id'],name_file,reply_to=message_id)
            except:pass
            os.remove(name_file)
        except:pass
        return True

    async def w_text_keshideh_reply(DICS,tuid):
        chat_id = DICS['chat_id']
        okicon = DICS['okicon']
        message_id = DICS['message_id']
        reply_id = DICS.get('is_reply',None)
        if not reply_id:
            await send_message(DICS,tx(f"روی پیام مورد نظر ریپلای کنید. {okicon}",2),message_id)
            return True
        try:
            rmsg = await client.get_messages(chat_id,ids=reply_id)
            if rmsg and rmsg.message:
                await send_message(DICS,font_kesh(rmsg.message),message_id)
            else:
                await send_message(DICS,tx(f"پیام یافت نشد. {okicon}",2),message_id)
        except:
            await send_message(DICS,tx(f"پیام یافت نشد. {okicon}",2),message_id)
        return True

    async def w_text_lash_reply(DICS,tuid):
        chat_id = DICS['chat_id']
        okicon = DICS['okicon']
        message_id = DICS['message_id']
        reply_id = DICS.get('is_reply',None)
        if not reply_id:
            await send_message(DICS,tx(f"روی پیام مورد نظر ریپلای کنید. {okicon}",2),message_id)
            return True
        try:
            rmsg = await client.get_messages(chat_id,ids=reply_id)
            if rmsg and rmsg.message:
                await send_message(DICS,font_lash(rmsg.message),message_id)
            else:
                await send_message(DICS,tx(f"پیام یافت نشد. {okicon}",2),message_id)
        except:
            await send_message(DICS,tx(f"پیام یافت نشد. {okicon}",2),message_id)
        return True

    async def w_text_shekasteh_reply(DICS,tuid):
        chat_id = DICS['chat_id']
        okicon = DICS['okicon']
        message_id = DICS['message_id']
        reply_id = DICS.get('is_reply',None)
        if not reply_id:
            await send_message(DICS,tx(f"روی پیام مورد نظر ریپلای کنید. {okicon}",2),message_id)
            return True
        try:
            rmsg = await client.get_messages(chat_id,ids=reply_id)
            if rmsg and rmsg.message:
                await send_message(DICS,font_shec(rmsg.message),message_id)
            else:
                await send_message(DICS,tx(f"پیام یافت نشد. {okicon}",2),message_id)
        except:
            await send_message(DICS,tx(f"پیام یافت نشد. {okicon}",2),message_id)
        return True

    async def w_nickname_reply(DICS,tuid):
        chat_id = DICS['chat_id']
        message_id = DICS['message_id']
        ckey = str(chat_id)
        tus = str(tuid)
        nickname = 'بدون لقب'
        if ckey in USERS and tus in USERS[ckey]:
            nickname = USERS[ckey][tus][2] or 'بدون لقب'
        await send_message(DICS,tx(f"لقبش : {nickname}"),message_id)
        return True

    async def w_asl_reply(DICS,tuid):
        chat_id = DICS['chat_id']
        message_id = DICS['message_id']
        ckey = str(chat_id)
        tus = str(tuid)
        infouser = 'بدون اصل'
        if ckey in USERS and tus in USERS[ckey]:
            infouser = USERS[ckey][tus][3] or 'بدون اصل'
        await send_message(DICS,tx(f"اصلش : {infouser}"),message_id)
        return True

    async def w_rank_reply(DICS,tuid):
        message_id = DICS['message_id']
        rank = getrank(tuid,DICS)
        await send_message(DICS,tx(f"مقامش : {rank}"),message_id)
        return True

    async def w_id_reply(DICS,tuid):
        message_id = DICS['message_id']
        await send_message(DICS,tx(f"ایدی عددیش : {tuid}",2),message_id)
        return True

    async def w_info_reply(DICS,tuid):
        chat_id = DICS['chat_id']
        message_id = DICS['message_id']
        ckey = str(chat_id)
        tus = str(tuid)
        rank = getrank(tuid,DICS)
        mess = tx(f"مقام 「 {rank} 」",4)
        if ckey in USERS and tus in USERS[ckey]:
            udata = USERS[ckey][tus]
            nickname = udata[2] or 'بدون لقب'
            infouser = udata[3] or 'ناشناس'
            countms = udata[0]
            countwr = udata[1]
            mess += tx(f"لقب : {nickname}")
            mess += tx(f"اصل : {infouser}")
            mess += tx(f"تعداد پیام : {countms}")
            mess += tx(f"تعداد اخطار : {countwr}")
        await send_message(DICS,mess,message_id)
        return True

    async def w_msg_count_reply(DICS,tuid):
        chat_id = DICS['chat_id']
        message_id = DICS['message_id']
        ckey = str(chat_id)
        tus = str(tuid)
        count = 0
        if ckey in USERS and tus in USERS[ckey]:
            count = USERS[ckey][tus][0]
        await send_message(DICS,tx(f"تعداد پیامش : {count}"),message_id)
        return True

    async def w_warn_count_reply(DICS,tuid):
        chat_id = DICS['chat_id']
        message_id = DICS['message_id']
        ckey = str(chat_id)
        tus = str(tuid)
        count = 0
        if ckey in USERS and tus in USERS[ckey]:
            count = USERS[ckey][tus][1]
        await send_message(DICS,tx(f"تعداد اخطارش : {count}"),message_id)
        return True

    async def w_kick_reply(DICS,tuid):
        chat_id,okicon = DICS['chat_id'],DICS['okicon']
        fn = await getname(client,tuid)
        if await is_protected(DICS,tuid,fn):return True
        try:
            await client.kick_participant(chat_id,tuid)
            text = tx(f"کاربر 「 {fn} 」 اخراج شد و می‌تواند دوباره عضو شود. {okicon}",2)
        except Exception as e:
            print(f'خطا در اخراج {tuid}:',e)
            text = tx(f"کاربر 「 {fn} 」 اخراج نشد؛ ربات باید ادمین با دسترسی بن باشد. {okicon}",2)
        await send_message(DICS,text,DICS['message_id'],entities=await build_mention_entities(client,[(fn,tuid)],text,2))
        return True

    async def w_unmute_reply(DICS,tuid):
        okicon = DICS['okicon']
        fn = await getname(client,tuid)
        try:
            await client.edit_permissions(DICS['chat_id'],tuid)
            text = tx(f"میوت کاربر 「 {fn} 」 برداشته شد. {okicon}",2)
        except Exception as e:
            print(f'خطا در حذف میوت {tuid}:',e)
            text = tx(f"میوت کاربر 「 {fn} 」 برداشته نشد. {okicon}",2)
        await send_message(DICS,text,DICS['message_id'],entities=await build_mention_entities(client,[(fn,tuid)],text,2))
        return True

    async def mute_command(DICS,msg,arg):
        # میوت [@کاربر|آیدی] [عدد] [دقیقه|ساعت|روز] ؛ بدون عدد یعنی دائمی
        okicon,message_id = DICS['okicon'],DICS['message_id']
        parts = arg.split()
        if not DICS['is_reply'] and len(parts)==2 and parts[1] in TIME_UNITS:
            await send_message(DICS,'روی پیام عضو پاسخ دهید یا قبل از مدت شناسه بگذارید.',message_id)
            return True
        if DICS['is_reply']:tuid = await resolvefromreply(client,msg)
        else:tuid = next(iter(await resolvetargets(client,parts.pop(0))),None) if parts else None
        if not tuid:
            await send_message(DICS,tx(f"کاربر یافت نشد. {okicon}",2),message_id)
            return True
        unit = parts[1] if len(parts) > 1 else 'دقیقه'
        if len(parts) > 2 or unit not in TIME_UNITS or (parts and not (parts[0].isdecimal() and int(parts[0]) > 0)):
            await send_message(DICS,tx(f"زمان نامعتبر است. مثال: میوت 10 دقیقه {okicon}",2),message_id)
            return True
        # سروش محدودیت بیش از ۳۶۶ روز را دائمی حساب می‌کند
        seconds = min(int(parts[0]) * TIME_UNITS[unit],366 * 86400) if parts else 0
        fn = await getname(client,tuid)
        if await is_protected(DICS,tuid,fn):return True
        try:
            await client.edit_permissions(DICS['chat_id'],tuid,timedelta(seconds=seconds) if seconds else None,send_messages=False)
            text = tx(f"کاربر 「 {fn} 」 {'به مدت ' + time_pass(seconds) if seconds else 'به صورت دائمی'} میوت شد. {okicon}",2)
        except Exception as e:
            print(f'خطا در میوت {tuid}:',e)
            text = tx(f"کاربر 「 {fn} 」 میوت نشد؛ ربات باید ادمین با دسترسی بن باشد. {okicon}",2)
        await send_message(DICS,text,message_id,entities=await build_mention_entities(client,[(fn,tuid)],text,2))
        return True

    def tag_display_name(ckey,uid):
        udata = USERS.get(ckey,{}).get(str(uid)) if isinstance(USERS.get(ckey),dict) else None
        if udata:
            if len(udata) > 2 and udata[2] and udata[2] != 'بدون لقب':return str(udata[2])
            if len(udata) > 5 and udata[5]:return str(udata[5])
        return 'کاربر'

    tagging = {}
    tag_last = {}
    tag_options={'تگ مدیران':'1','تگ فعال':'2','تگ تصادفی':'3','تگ همه':'4'}

    async def run_tag_all(d,target,choice):
        chat,g,actor = d['chat_id'],d['GROUP'],d['sender_id']
        async def reply(msg):
            await send_message(d,msg,d['message_id'],metadata=False)
        if chat in tagging:
            await reply('تگ دیگری در جریان است. برای توقف «لغو تگ» بفرستید.')
            return
        if time.monotonic()-tag_last.get(chat,-120)<60:
            await reply('بین دو تگ گروهی یک دقیقه فاصله بگذارید.')
            return
        cancel=tagging[chat]=asyncio.Event()
        try:
            kind=types.ChannelParticipantsAdmins if choice=='1' else types.ChannelParticipantsRecent
            members=await client.get_participants(chat,filter=kind())
            total=getattr(members,'total',None)
            if choice=='4' and (not isinstance(total,int) or total<=0 or max(total,len(members))>=300):
                await reply('تگ همه فقط برای گروه با تعداد مشخص کمتر از ۳۰۰ نفر است.')
                return
            by_id={m.id:m for m in members if getattr(m,'id',0)>0 and m.id!=BOTID
                   and not getattr(m,'bot',False) and not getattr(m,'deleted',False)}
            ids=list(by_id)
            if choice=='2':
                users=USERS.get(str(chat),{})
                ids=[i for i in ids if users.get(str(i)) and users[str(i)][0]>0]
                ids.sort(key=lambda i:-users[str(i)][0])
                ids=ids[:150]
            elif choice=='3':
                ids=random.sample(ids,min(len(ids),random.randint(100,200)))
            if not ids:
                await reply('کاربری برای تگ پیدا نشد.')
                return
            sent=0
            for start in range(0,len(ids),30):
                names,entities,pos=[],[],0
                for uid in ids[start:start+30]:
                    m=by_id[uid]
                    name=' '.join(filter(None,[getattr(m,'first_name',None),getattr(m,'last_name',None)]))
                    name=' '.join(name.split())[:55] or getattr(m,'username',None) or tag_display_name(str(chat),uid)
                    try:
                        peer=sputils.get_input_peer(m)
                        ref=types.InputUser(peer.user_id,peer.access_hash)
                        entities.append(types.InputMessageEntityMentionName(offset=pos,length=len(name),user_id=ref))
                    except (TypeError,ValueError,AttributeError):continue
                    names.append(name)
                    pos+=len(name)+1
                if cancel.is_set() or not g['state'] or not is_premium(g) or getranknum(actor,dict(d,OWNER=g['owner'],FULL_ADMINS=g['full_admins'],ADMINS=g['admins']))<2:return
                if names:
                    await send_message(d,' '.join(names),target,metadata=False,entities=entities)
                    tag_last[chat]=time.monotonic()
                    sent+=len(names)
                if start+30<len(ids):await asyncio.sleep(1)
            if sent<len(ids):await reply(f'تگ ارسال‌شده {sent} از {len(ids)} نفر. اطلاعات برخی اعضا ناقص بود.')
        except Exception as exc:
            print('خطای تگ',type(exc).__name__)
            await reply('دریافت اعضا یا ارسال تگ ناموفق بود. دسترسی ربات را بررسی کنید.')
        finally:
            tagging.pop(chat,None)

    async def unpin(DICS,reply_id):
        try:
            await client.unpin_message(DICS['chat_id'],reply_id)
            mess = f"{'پین پیام' if reply_id else 'پین تمام پیام ها'} برداشته شد."
        except Exception as e:
            print('خطا در حذف پین:',e)
            mess = "برداشتن پین ناموفق بود."
        await send_message(DICS,tx(f"{mess} {DICS['okicon']}",2),DICS['message_id'])
        return True

    async def w_unpin_reply(DICS,tuid):return await unpin(DICS,DICS['is_reply'])
    async def w_unpin_all(DICS):return await unpin(DICS,None)

    async def set_template(DICS,key,label):
        okicon,message_id = DICS['okicon'],DICS['message_id']
        rmsg = await client.get_messages(DICS['chat_id'],ids=DICS['is_reply'])
        if rmsg and rmsg.message:
            DICS['GROUP'][key] = rmsg.message
            await send_message(DICS,tx(f"{label} با موفقیت تنظیم شد. {okicon}",2),message_id)
        else:await send_message(DICS,tx(f"پیام یافت نشد. {okicon}",2),message_id)
        return True

    async def w_set_welcome_reply(DICS,tuid):return await set_template(DICS,'welcome','خوشامدگویی')
    async def w_set_bye_reply(DICS,tuid):return await set_template(DICS,'bye','خدافظی')

    async def w_list_words(DICS):
        mess,empty = tx("لیست کلمات",4),True
        for words in [SPK.get(str(DICS['chat_id']),{})]:
            for word in words:
                mess += tx(f"{word} : {len(words[word])} پاسخ",1)
                empty = False
        if empty:mess += tx("لیست کلمات خالی است.")
        await send_message(DICS,mess,DICS['message_id'])
        return True

    async def w_version(DICS):
        await send_message(DICS,tx(f"آرنو نسخه {VERSION} {DICS['okicon']}",2),DICS['message_id'])
        return True

    async def w_help(DICS):
        TIP = DICS['TIP']
        sections = [(0,"کاربران",[
            "امارم | امارش | لقب | اصل | مقام | مالک",
            "قوانین | لینک | بنر | محدودیت | تاریخ | ساعت",
            "راهنما پیو | راهنما حفاظت | راهنما مدیریت اعضا | خرید اشتراک",
            "گزارش (ریپلای روی پیام متخلف)",
            "تاس | سکه | عدد شانسی | جوک | چالش | فکت | بیو | داستان | فال",
        ]),(2,"مدیریت کاربر (ریپلای یا آیدی)",[
            "بن | رفع محدودیت | اخراج | اخطار | حذف اخطار",
            "میوت | میوت 10 دقیقه | میوت 2 ساعت | حذف میوت",
            "سکوت | حذف سکوت | معاف | حذف معاف | کیل | حذف کیل",
            "ارتقا | برکناری | تنظیم لقب X | تنظیم اصل X",
            "تگ (فقط اشتراک ویژه): بنویسید تگ ← 1 ادمین‌ها | 2 تعداد ۱۵۰ کاربر فعال | 3 بین ۱۰۰ تا ۲۰۰ کاربر تصادفی | 4 کل گروه (کمتر از ۳۰۰ کاربر)",
        ]),(2,"قفل و داشبورد",[
            "لینک بسته | لینک باز (نام همه قفل ها: لیست قفل)",
            "بن لینک خاموش | اخطار لینک خاموش | تنظیم اخطار لینک 5",
            "گروه بسته | گروه باز | ضد فش روشن | ضد تبچی روشن",
            "داشبورد | خوشامدگویی خاموش | دستور جوک خاموش",
            "فیلتر X | حذف فیلتر X | لیست فیلتر",
            "جوین اجباری @channel | حذف جوین اجباری @channel",
        ]),(2,"تنظیمات گروه",[
            "پین | انپین | انپین همه (دو مورد اول با ریپلای)",
            "تنظیم خوشامدگویی | تنظیم خدافظی | تنظیم قوانین | تنظیم بنر | ثبت بنر (ریپلای؛ عکس و کپشن پیام)",
            "تنظیم فونت X | تنظیم شکل X | تنظیم علامت X | افزودن کلید X | حذف کلید X",
            "ثبت یادداشت X | لیست یادداشت | اپدیت لیست ادمین | امار گپ | لیست ها",
        ]),(2,"تایمر (هر دستور در یک خط)",[
            "تایمر 23:30  ⇐ خط بعد: گروه بسته",
            "تایمر 7:00  ⇐ خط بعد: گروه باز",
            "تایمر 1 ساعت - 5  ⇐ خط بعد: ساعت",
            "لیست تایمر | حذف تایمر 0",
        ]),(3,"مالک",[
            "ویژه | حذف 50 | حذف 50 @user | حذف تمام پیام ها",
        ]),(4,"سازنده",[
            "فعال | غیرفعال | مالک (ریپلای) | شارژ گروه 30 | افزودن @user | جوین لینک | لفت",
            "در پیوی: گروه ها | اشتراک آیدی 30 | قطع اشتراک آیدی | همگانی X | بکاپ | پنل",
        ])]
        raw = (getattr(getattr(DICS.get('event'), 'message', None), 'message', '') or '').replace('آ','ا').strip()
        cat = ''
        if raw.startswith('لیست دستورات '):cat = raw[len('لیست دستورات '):].strip()
        elif raw.startswith('راهنما '):cat = raw[len('راهنما '):].strip()
        cat = {'مدیریت':'مدیریت گروه','تنظیمات':'تنظیمات گروه'}.get(cat,cat)
        guides = {
            'کاربر':(0,['کاربران']),
            'سرگرمی':(0,['__fun__']),
            'مدیریت گروه':(2,['مدیریت کاربر (ریپلای یا آیدی)','قفل و داشبورد']),
            'تنظیمات گروه':(2,['تنظیمات گروه','تایمر (هر دستور در یک خط)']),
            'مالک':(3,['مالک']),
            'سازنده':(4,['سازنده']),
        }
        by_title = {title:lines for _,title,lines in sections}
        if cat and cat != 'کامل':
            if cat not in guides:
                await send_message(DICS,tx("راهنما کاربر | راهنما سرگرمی | راهنما مدیریت گروه | راهنما تنظیمات گروه | راهنما مالک | راهنما سازنده | راهنما کامل",2),DICS['message_id'],metadata=False)
                return True
            rank,titles = guides[cat]
            if TIP < rank:
                await send_message(DICS,tx(f"این راهنما برای مدیران گروه است. {ST['ok']}",2),DICS['message_id'],metadata=False)
                return True
            mess = tx(f"راهنمای {cat}",4)
            for title in titles:
                if title == '__fun__':
                    mess += tx("سرگرمی و لقب و مقام",1) + tx(by_title['کاربران'][3],2) + '\n' + tx(by_title['کاربران'][2],2) + '\n' + tx(by_title['کاربران'][0],2) + '\n'
                else:
                    mess += tx(title,1) + ''.join(tx(line,2) + '\n' for line in by_title[title]) + '\n'
            await send_message(DICS,mess,DICS['message_id'],metadata=False)
            return True
        mess = tx("راهنما",4)
        if not cat:
            mess += tx("کدام راهنما را می‌خواهی؟ برای هر بخش جدا بنویسید:",1)
            for guide_name in guides:mess += tx(f"راهنما {guide_name}",2) + '\n'
            mess += tx("برای دیدن همه دستورها بنویسید: راهنما کامل",2) + '\n\n'
        for rank,title,lines in sections:
            if TIP < rank:continue
            mess += tx(title,1) + ''.join(tx(line,2) + '\n' for line in lines) + '\n'
        await send_message(DICS,mess,DICS['message_id'],metadata=False)
        return True

    list_command_owner_reply = {
        'ویژه':w_promote_fulladmin,'مالک':w_promote_owner,'برکناری':w_demote_admin
    }
    list_command_owner = {
        'لفت':w_leave_group,'ترک':w_leave_group,
        'حذف شارژ':w_delete_charge,'حذف شارژ گروه':w_delete_charge
    }
    list_command_owner_reply_keys = tuple(list_command_owner_reply.keys())

    list_command_gold_reply = {
        'ویژه':w_promote_fulladmin,'برکناری':w_demote_admin
    }
    list_command_gold = {
        'پاکسازی لیست ویژه':w_clear_fulladmins,
        'پاکسازی لیست سیاه':w_clear_blacklist,
        'پاکسازی لیست بن':w_clear_blacklist,
        'حذف تمام اخطارها':w_clear_all_warnings,
        'حذف تمام اخطار ها':w_clear_all_warnings,
        'شارژ گروه':w_show_charge,
    }
    list_command_gold_reply_keys = tuple(list_command_gold_reply.keys())
    list_command_gold_keys = tuple(list_command_gold.keys())
    # سازنده به همه دستورهای مالک گروه هم دسترسی دارد
    list_command_owner.update(list_command_gold)
    list_command_owner_keys = tuple(list_command_owner.keys())

    list_command_fulladmins_reply = {
        'بن':w_ban_reply,'پین':w_pin_reply,'ارتقا':w_promote_admin_reply,'برکناری':w_demote_admin_reply,'سکوت':w_silent_reply,'معاف':w_exempt_reply,'کیل':w_kill_reply,
        'اخطار':w_warning_reply,'امار':w_status_reply,'رفع محدودیت':w_unban_reply,'حذف اخطار':w_remove_warning_reply,
        'حذف سکوت':w_remove_silent_reply,'حذف معاف':w_remove_exempt_reply,'حذف کیل':w_remove_kill_reply,
        'طول پیام':w_message_length,
        'تنظیم قوانین':w_set_rules_reply,'ثبت قوانین':w_set_rules_reply,'Info':w_message_infos,
        'حذف لقب':w_remove_nickname_reply,'حذف اصل':w_remove_info_reply,'تنظیم بنر':w_set_banner_reply,'ثبت بنر':w_set_banner_reply,
        'اخراج':w_kick_reply,'حذف میوت':w_unmute_reply,'انپین':w_unpin_reply,'حذف پین':w_unpin_reply,
        'تنظیم خوشامدگویی':w_set_welcome_reply,'تنظیم خدافظی':w_set_bye_reply
    }
    list_command_fulladmins_reply_keys = tuple(list_command_fulladmins_reply.keys())

    list_command_fulladmins = {
        'امارم':w_status_me,'مقامم':w_status_me,'اینفوم':w_status_me,'امارش':w_status_me,
        'داشبورد':w_dashboard,
        'لیست':w_list_lists,'لیست ها':w_list_lists,
        'امار گپ':w_status_gap,'امار گروه':w_status_gap,
        'امار اعضا':w_status_users,
        'امار کل':w_status_all,
        'امار پیام':w_reports,'گزارشات':w_reports,
        'وضعیت گروه':w_status_group,'وضعیت گپ':w_status_group,
        'پاکسازی تایمر':w_reset_timer,
        'ریست داشبورد':w_reset_dashboard,
        'ریست قفل':w_reset_locks,'ریست قفل ها':w_reset_locks,
        'ریست دستورات':w_reset_commands,
        'ریست قوانین':w_reset_rules,
        'ریست خدافظی':w_reset_bye,'ریست خدافزی':w_reset_bye,
        'ریست خوشامدگویی':w_reset_welcome,
        'ریست بنر':w_reset_banner,
        'ریست علامت':w_reset_symbol,
        'ریست فونت':w_reset_font,
        'ریست کلید':w_reset_keys,'ریست لیست کلید':w_reset_keys,
        'ریست شکل':w_reset_shape,
        'لیست ویژه':w_list_fulladmins,
        'لیست سکوت':w_list_silents,
        'لیست معاف':w_list_exempts,
        'لیست کیل':w_list_kills,
        'لیست کلید':w_list_keys,
        'لیست فیلتر':w_list_filters,
        'لیست متادیتا':w_list_metadata,
        'لیست ادمین':w_list_admins,
        'لیست قفل':w_list_locks,
        'لیست جوین اجباری':w_list_joining,
        'بررسی مجدد جوین اجباری':w_recheck_joining,
        'ریست جوین اجباری':w_recheck_joining,
        'لیست یادداشت':w_list_notes,
        'لیست تایمر':w_list_timer,
        'اپدیت لیست ادمین':w_update_admins,
        'حذف پیام مدیریتی':w_delete_managing_msgs,
        'حذف پیام ربات':w_delete_robot_msgs,
        'اپدیت گروه':w_update_group,
        'باز کردن قفل ها':w_open_locks,
        'بستن قفل ها':w_close_locks,
        'باز کردن دستورات':w_open_commands,
        'بستن دستورات':w_close_commands,
        'باز کردن داشبورد':w_open_dashboard,
        'بستن داشبورد':w_close_dashboard,
        'حذف علامت':w_delete_symbol,
        'انپین همه':w_unpin_all,'لیست کلمات':w_list_words,
    }
    list_command_fulladmins_keys = tuple(list_command_fulladmins.keys())

    list_command_users_reply = {
        'کشیده':w_text_keshideh_reply,'لش':w_text_lash_reply,'شکسته':w_text_shekasteh_reply,
        'لقب':w_nickname_reply,'لقبش':w_nickname_reply,
        'اصل':w_asl_reply,'اصلش':w_asl_reply,
        'مقام':w_rank_reply,'مقامش':w_rank_reply,
        'ایدی عددی':w_id_reply,'ایدی عددیش':w_id_reply,
        'اینفو':w_info_reply,'امار':w_info_reply,'امارش':w_info_reply,'اینفوش':w_info_reply,
        'تعداد پیام':w_msg_count_reply,'تعداد پیامش':w_msg_count_reply,
        'تعداد اخطار':w_warn_count_reply,'تعداد اخطارش':w_warn_count_reply,
    }
    list_command_users_reply_keys = tuple(list_command_users_reply.keys())

    list_command_users = {
        'اینفو':w_info_me,'اینفوم':w_info_me,'امارم':w_info_me,'امار':w_info_me,
        'تاس':w_dice,
        'لینک':w_link,
        'تاریخ':w_date,'تقویم':w_date,
        'ساعت':w_clock,
        'مالک':w_owner_mention,
        'ایدی عددی گپ':w_chat_id,'ایدی عددی گروه':w_chat_id,
        'سکه':w_coin,
        'جوک':w_joke,'چالش':w_challenge,'بیو':w_bio,'فکت':w_fact,
        'اعتراف':w_confession,'دانستنی':w_trivia,'داستان':w_story,'تکست':w_text,'گنگ':w_gang,
        'انگیزشی':w_motivation,'ذکر':w_zekr,'فال':w_fal,
        'لقب':w_nickname_me,'اصل':w_asl_me,'اصلم':w_asl_me,
        'مقام':w_rank_me,'مقامم':w_rank_me,
        'ایدی عددیم':w_id_me,
        'خوشامدگویی':w_welcome_show,'خدافظی':w_bye_show,
        'بنر':w_banner_show,'قوانین':w_rules_show,'محدودیت':w_limits_show,
        'سازنده':w_maker_mention,
        'پروفایل':w_profile,'بکگراند':w_background,'والپیپر':w_background,
        'پروکسی':w_proxy,'فتوگرافی':w_photography,
        'ارز':w_currency,'دقت':w_precision,'حق':w_rights,
        'عدد شانسی':w_random_number,
        'تعداد پیام':w_msg_count_me,'تعداد پیامم':w_msg_count_me,
        'تعداد اخطار':w_warn_count_me,'تعداد اخطارم':w_warn_count_me,
        'پ ن پ':w_pnp,
        'راهنما':w_help,'لیست دستورات':w_help,'ورژن':w_version,'نسخه':w_version,
    }
    list_command_users_keys = tuple(list_command_users.keys())

    _filter_res = {}

    def _bad_word_re(filters_list):
        key = tuple(filters_list)
        pat = _filter_res.get(key)
        if pat is None:
            words = [w for w in list(filters_list) + LISTFILTERPRO if w]
            pat = re.compile('|'.join(re.escape(w.lower()) for w in words)) if words else None
            if len(_filter_res) > 50:_filter_res.clear()
            _filter_res[key] = pat
        return pat

    def check_msg_violations(msg,filters_list):
        reports = {}
        text = (msg.message or '').replace('آ','ا')
        lower_text = text.lower()
        entity_names = {type(e).__name__ for e in msg.entities or []}
        fwd = getattr(msg,'fwd_from',None)
        if fwd:
            reports[9] = 'فوروارد'
            if fwd.channel_post:reports[12] = 'پست'
        if text:
            if community.link(msg):reports[8]='لینک'
            if '@' in text:reports[7] = 'ایدی'
            xc = ''.join(ch for ch in community.normalize(lower_text) if ch in TPE)
            pat = _bad_word_re(filters_list)
            if pat:
                m = pat.search(xc)
                if m:reports[15] = f'فحش 「 {m.group(0)} 」'
            if entity_names & {'MessageEntityBold','MessageEntityItalic','MessageEntityUnderline','MessageEntityCode','MessageEntityPre','MessageEntityTextUrl','MessageEntityUrl','MessageEntityMention','MessageEntityHashtag'}:
                reports[19] = 'متادیتا'
            if any(ch in TEGX for ch in lower_text):reports[18] = 'انگلیسی'
            if text.count('\n') + 1 >= HANG_LINES or len(text) > HANG_CHARS:reports[20] = 'کد هنگی'
        message_type = detect_message_type(msg)
        if message_type in ListLockNames:
            lock_idx = ListLockNames[message_type]
            reports[lock_idx] = ListLocks_R[lock_idx]
        return reports

    def check_spam(chat_id,sender_id,command):
        # آنتی‌اسپم ملایم و استاندارد: هر کاربر جدا شمرده می‌شود؛ فلاد سریع یا تکرار یک پیام در بازه طولانی
        # پیام بلند به‌تنهایی اسپم نیست (آن کار قفل کد هنگی است) و بین دو اخطار پیاپی هم فاصله خنک‌شدن هست تا یک burst سریع فوراً به بن نرسد
        now = utils.get_iran_timestamp()
        key = (str(chat_id),str(sender_id))
        if len(spm) > 2000:
            for stale in [k for k,v in spm.items() if not v or now - v[-1][0] > SPAM_REPEAT_WINDOW]:
                del spm[stale]
                spam_last.pop(stale,None)
        hist = spm.setdefault(key,[])
        hist.append((now,' '.join(command.split()).lower()))
        hist[:] = [x for x in hist if now - x[0] <= SPAM_REPEAT_WINDOW]
        del hist[:-20]

        label = None
        if sum(1 for ts,_ in hist if now - ts <= SPAM_FLOOD_WINDOW) >= SPAM_FLOOD_COUNT:
            label = 'اسپم 「 ارسال پیام‌های سریع 」'
        elif command:
            norm = ' '.join(command.split()).lower()
            if sum(1 for _,text in hist if text == norm) >= SPAM_REPEAT_COUNT:
                label = 'اسپم 「 ارسال پیام تکراری 」'
        if label and now-spam_last.get(key,0)<SPAM_COOLDOWN:return 'تکرار اسپم'
        if label:spam_last[key] = now
        return label

    async def commands_colection(client:SoroushClient,chat_id,sender_id,event,has_timer=False,silent=False):
        try:
            msg = event.message
            command = (msg.message or '').replace('آ','ا').strip()
            wordCount = command.count(" ")
            is_edit = isinstance(event,events.MessageEdited.Event)
            if has_timer:
                is_reply_message,message_id = None,None
            else:
                reply_to = getattr(msg,'reply_to',None)
                is_reply_message = getattr(reply_to,'reply_to_msg_id',None) if reply_to else None
                message_id = resolve_message_id(event,msg)
            ResultSend,ismanag = False,False
            GROUP = GROUPS.get(str(chat_id), {})
            OWNER,FULL_ADMINS,ADMINS,ST,SETTING_KEYS,LOCKS_KEYS,FILTERS = GROUP['owner'],GROUP['full_admins'],GROUP['admins'],GROUP['types'],list(GROUP['setting']),list(GROUP['locks']),GROUP['filterlist']
            ORD_KEYS = list(GROUP['keys'])
            if sender_id == CODER:TIP = 4
            elif sender_id == CREATOR:TIP = 4
            elif sender_id == OWNER:TIP = 3
            elif str(sender_id) in FULL_ADMINS:TIP = 2
            elif str(sender_id) in ADMINS:TIP = 1
            else:TIP=0
            okicon = GROUP['types']['ok']
            DICS = {
                'GROUP':GROUP,
                'sender_id':sender_id,
                'chat_id':chat_id,
                'message_id':message_id,
                'LOCKS_KEYS':LOCKS_KEYS,
                'SETTING_KEYS':SETTING_KEYS,
                'ORD_KEYS':ORD_KEYS,
                'is_reply':is_reply_message,
                'ismanag':ismanag,
                'TIP':TIP,
                'OWNER':OWNER,
                'FULL_ADMINS':FULL_ADMINS,
                'ADMINS':ADMINS,
                'okicon':okicon,
                'event':event,
                'silent':silent,
            }
            if is_edit:command=""
            if TIP >= 4:
                if command:
                    match command:
                        case 'غیرفعال' | 'غیر فعال':
                            if GROUP['state']:
                                await send_message(DICS,tx(f'ربات غیرفعال شد. {okicon}',2),message_id)
                                GROUP['state'] = False
                                return True
                            else:
                                await send_message(DICS,tx(f'ربات از قبل غیرفعال بود. {okicon}',2),message_id)
                        case 'فعال':
                            USERS.setdefault(str(chat_id),{})
                            if not GROUP['state']:
                                await send_message(DICS,tx(f'ربات فعال شد. {okicon}',2),message_id)
                                GROUP['state'] = True
                                return True
                            elif GROUP['state']:
                                await send_message(DICS,tx(f'ربات از قبل فعال بود. {okicon}',2),message_id)
                                return True
                if not GROUP['state']:return True
            if not GROUP['state']:return True

            if not is_premium(GROUP):
                if has_timer or await free_group(DICS,msg,command,is_edit):return True
            elif command == 'اشتراک':
                await send_message(DICS,tx(f"اشتراک گروه: {plan_text(GROUP)}. {okicon}",2),message_id)
                return True
            elif not has_timer:
                now=utils.get_iran_timestamp()
                if GROUP.get('silent_until',{}).get(str(sender_id),now+1)<=now:community.expire(GROUP,now)
                if TIP == 0 and str(sender_id) in GROUP['black_list']:
                    entry = GROUP['black_list'][str(sender_id)]
                    try:await client.delete_messages(chat_id,[message_id])
                    except Exception as e:print('خطا در حذف پیام:',e)
                    if await ban_member(chat_id,sender_id):
                        entry[1] = 0
                        mess = tx(f'کاربر {entry[0]} بدلیل قرارگیری در لیست کیل حذف شد. {okicon}')
                        await send_message(DICS,mess,None,entities=await build_mention_entities(client,[(entry[0],sender_id)],mess,2))
                    return True
                if TIP == 0 and str(sender_id) in GROUP['silent_list']:
                    await client.delete_messages(chat_id,[message_id])
                    return True
                if TIP == 0 and str(sender_id) not in GROUP['exempt_list']:
                    fresh=max(GROUP.get(k,{}).get(str(sender_id),0) for k in ('new_until','raid_members'))>now
                    if community.locked(GROUP,now) or (fresh and (msg.media or msg.fwd_from or '@' in command or community.link(msg))):
                        await client.delete_messages(chat_id,[message_id])
                        GROUP['guard_deletes']=GROUP.get('guard_deletes',0)+1
                        return True
                    reports = check_msg_violations(msg,FILTERS)
                    if int(LOCKS_KEYS[16]) == 0 and not is_edit:
                        spam = check_spam(chat_id,sender_id,command)
                        if spam:reports[16] = spam
                    for lock_step,label in reports.items():
                        if int(LOCKS_KEYS[lock_step]):continue
                        try:await client.delete_messages(chat_id,[message_id])
                        except Exception as e:print('خطا در حذف پیام:',e)
                        type_key = ListLocks_R[lock_step]
                        GROUP['type_messages'][type_key] = GROUP['type_messages'].get(type_key,0) + 1
                        if label!="تکرار اسپم" and int(SETTING_KEYS[5]) and int(GROUP['locks_ban'][lock_step]):
                            await warn_or_ban(DICS,sender_id,lock_step,label.split(' 「 ')[0])
                        return True
                    if GROUP.get('slow') and not is_edit:
                        key=(chat_id,sender_id)
                        if now-last_post.get(key,0)<GROUP['slow']:
                            await client.delete_messages(chat_id,[message_id])
                            return True
                        if len(last_post)>50000:last_post.pop(next(iter(last_post)))
                        last_post[key]=now
                if not is_edit:count_message(chat_id,sender_id,GROUP)
                # ری‌اکشن هم رویداد ادیت می‌فرستد؛ نباید دستور دوباره اجرا شود
                else:return True
                if TIP <= 1 and not int(SETTING_KEYS[0]):return True
                if command and await extras(DICS,command,True):return True
            if has_timer and (command in tag_options or command in ('تگ','لغو تگ')):return True
            tag_key = (str(chat_id),sender_id)
            if not has_timer and TIP>=2 and is_premium(GROUP):
                if command=='لغو تگ':
                    tag_pending.pop(tag_key,None)
                    if chat_id in tagging:tagging[chat_id].set()
                    await send_message(DICS,'تگ متوقف شد.',message_id)
                    return True
                if command in tag_options:
                    tag_pending.pop(tag_key,None)
                    await run_tag_all(DICS,is_reply_message or message_id,tag_options[command])
                    return True
            pending_tag = tag_pending.get(tag_key)
            if pending_tag and (time.time() > pending_tag['expires'] or TIP < 2 or not is_premium(GROUP)):
                tag_pending.pop(tag_key,None)
                pending_tag = None
            if not has_timer and pending_tag and command.strip().translate(str.maketrans('۱۲۳۴','1234')) in ('1','2','3','4'):
                tag_pending.pop(tag_key,None)
                await run_tag_all(DICS,pending_tag['target'],command.strip().translate(str.maketrans('۱۲۳۴','1234')))
                return True

            if command:
                if not ResultSend:
                    if TIP == 4 and not ResultSend:
                        if is_reply_message and command in list_command_owner_reply_keys:
                            tuid = await resolvefromreply(client,msg)
                            if tuid:
                                fn = list_command_owner_reply[command]
                                await fn(DICS,tuid)
                                ResultSend = True
                        elif command in list_command_owner_keys:
                            fn = list_command_owner[command]
                            await fn(DICS)
                            ResultSend = True
                        elif not is_reply_message:
                            if command.startswith('ویژه '):
                                arg = command[4:].strip()
                                tuids = await resolvetargets(client,arg)
                                if tuids:await promote_fulladmin(client,tuids,chat_id,DICS,okicon,message_id,OWNER,FULL_ADMINS,GROUP)
                                else:await send_message(DICS,tx(f"کاربر یافت نشد. {okicon}",2),message_id)
                                ResultSend = True
                            elif command.startswith('مالک '):
                                arg = command[4:].strip()
                                tuids = await resolvetargets(client,arg)
                                if tuids:await promote_owner(client,tuids[0],chat_id,DICS,okicon,message_id,OWNER,GROUP)
                                else:await send_message(DICS,tx(f"کاربر یافت نشد. {okicon}",2),message_id)
                                ResultSend = True
                            elif command.startswith('برکناری '):
                                arg = command[7:].strip()
                                tuids = await resolvetargets(client,arg)
                                if tuids:await demote_admin(client,tuids,chat_id,DICS,okicon,message_id,OWNER,FULL_ADMINS,ADMINS,GROUP)
                                else:await send_message(DICS,tx(f"کاربر یافت نشد. {okicon}",2),message_id)
                                ResultSend = True
                            elif command.startswith('افزودن ') and not command.startswith('افزودن کلید '):
                                arg = command[6:].strip()
                                if arg:await add_member(client,arg,chat_id,DICS,okicon,message_id)
                                else:await send_message(DICS,tx(f"کاربر یافت نشد. {okicon}",2),message_id)
                                ResultSend = True
                            elif command.startswith('جوین ') and not command.startswith(('جوین اجباری','جوین تکراری')):
                                arg = command[4:].strip()
                                if arg:await join_group(client,arg,DICS,okicon,message_id)
                                else:await send_message(DICS,tx(f"لینک/آیدی نامعتبر است. {okicon}",2),message_id)
                                ResultSend = True
                            elif command.startswith('شارژ گروه') or command.startswith('تنظیم شارژ'):
                                if command.startswith('شارژ گروه'):
                                    arg = command[9:].strip()
                                else:
                                    arg = command[10:].strip()
                                await charge_group(client,arg,chat_id,DICS,okicon,message_id,GROUP)
                                ResultSend = True
                    elif TIP == 3 and not ResultSend:
                        if is_reply_message and command in list_command_gold_reply_keys:
                            tuid = await resolvefromreply(client,msg)
                            if tuid:
                                fn = list_command_gold_reply[command]
                                await fn(DICS,tuid)
                                ResultSend = True
                        elif command in list_command_gold_keys:
                            fn = list_command_gold[command]
                            await fn(DICS)
                            ResultSend = True
                        elif not is_reply_message:
                            if command.startswith('ویژه '):
                                arg = command[4:].strip()
                                tuids = await resolvetargets(client,arg)
                                if tuids:await promote_fulladmin(client,tuids,chat_id,DICS,okicon,message_id,OWNER,FULL_ADMINS,GROUP)
                                else:await send_message(DICS,tx(f"کاربر یافت نشد. {okicon}",2),message_id)
                                ResultSend = True
                            elif command.startswith('برکناری '):
                                arg = command[7:].strip()
                                tuids = await resolvetargets(client,arg)
                                if tuids:await demote_admin(client,tuids,chat_id,DICS,okicon,message_id,OWNER,FULL_ADMINS,ADMINS,GROUP)
                                else:await send_message(DICS,tx(f"کاربر یافت نشد. {okicon}",2),message_id)
                                ResultSend = True

                    if TIP >= 2 and not ResultSend:
                        if is_reply_message and command in list_command_fulladmins_reply_keys:
                            tuid = await resolvefromreply(client,msg)
                            if tuid:
                                fn = list_command_fulladmins_reply[command]
                                await fn(DICS,tuid)
                                ResultSend = True
                        elif command in list_command_fulladmins_keys:
                            fn = list_command_fulladmins[command]
                            await fn(DICS)
                            ResultSend = True
                        elif command == 'میوت' or command.startswith('میوت '):
                            ResultSend = await mute_command(DICS,msg,command[4:])
                        elif command == 'تگ':
                            if not is_premium(GROUP):
                                await send_message(DICS,tx(f"این قابلیت مخصوص اشتراک ویژه است. {BUY_TEXT} {okicon}",2),message_id,metadata=False)
                            else:
                                tag_pending[(str(chat_id),sender_id)] = {'target':is_reply_message or message_id,'expires':time.time() + 120}
                                await send_message(DICS,tx("چه افرادی را تگ کنم؟\n▸ ۱) فقط ادمین‌های گروه\n▸ ۲) ۱۵۰ کاربر فعال گروه\n▸ ۳) حداکثر ۲۰۰ کاربر تصادفی گروه\n▸ ۴) کل گروه (فقط گروه‌های کمتر از ۳۰۰ کاربر)\nعدد ۱ یا ۲ یا ۳ یا ۴ را تا دو دقیقه بفرستید یا بنویسید لغو تگ.",2),message_id)
                            ResultSend = True
                        elif command.startswith('افزودن کلید ') or command.startswith('حذف کلید '):
                            word,keys = command.split(' ',2)[2].strip(),GROUP['main_keys']
                            if command.startswith('افزودن'):
                                if word not in keys:keys.append(word)
                                mess = f"کلید {word} اضافه شد."
                            elif word in keys:
                                keys.remove(word)
                                mess = f"کلید {word} حذف شد."
                            else:mess = f"کلید {word} یافت نشد."
                            await send_message(DICS,tx(f"{mess} {okicon}",2),message_id)
                            ResultSend = True
                        elif is_reply_message and wordCount >= 2 and command.startswith(('تنظیم لقب','ثبت لقب','تنظیم اصل','ثبت اصل')):
                            if command.startswith('تنظیم لقب'):
                                arg = command[9:].strip()
                                tuid = await resolvefromreply(client,msg)
                                if tuid:
                                    await w_set_nickname_reply(DICS,tuid,arg)
                                    ResultSend = True
                            elif command.startswith('ثبت لقب'):
                                arg = command[7:].strip()
                                tuid = await resolvefromreply(client,msg)
                                if tuid:
                                    await w_set_nickname_reply(DICS,tuid,arg)
                                    ResultSend = True
                            elif command.startswith('تنظیم اصل'):
                                arg = command[9:].strip()
                                tuid = await resolvefromreply(client,msg)
                                if tuid:
                                    await w_set_info_reply(DICS,tuid,arg)
                                    ResultSend = True
                            elif command.startswith('ثبت اصل'):
                                arg = command[7:].strip()
                                tuid = await resolvefromreply(client,msg)
                                if tuid:
                                    await w_set_info_reply(DICS,tuid,arg)
                                    ResultSend = True
                        elif not is_reply_message and wordCount > 0:
                            id_prefixes = ('بن ','سکوت ','معاف ','کیل ','حذف سکوت ','حذف معاف ','حذف کیل ','برکناری ','ارتقا ','رفع محدودیت ','اخطار ','حذف اخطار ','امار ','اخراج ','حذف میوت ')
                            is_id_command = False
                            for pfx in id_prefixes:
                                # «بن لینک خاموش» کلید داشبورد است نه بن کردن کاربر
                                if command.startswith(pfx) and command.split()[-1] not in TOGGLE_ON + TOGGLE_OFF:
                                    is_id_command = True
                                    arg = command[len(pfx):].strip()
                                    tuids = await resolvetargets(client,arg)
                                    if tuids:
                                        for tuid in tuids:
                                            if pfx.startswith('بن'):await w_ban_reply(DICS,tuid)
                                            elif pfx.startswith('سکوت'):await w_silent_reply(DICS,tuid)
                                            elif pfx.startswith('معاف'):await w_exempt_reply(DICS,tuid)
                                            elif pfx.startswith('کیل'):await w_kill_reply(DICS,tuid)
                                            elif pfx.startswith('حذف سکوت'):await w_remove_silent_reply(DICS,tuid)
                                            elif pfx.startswith('حذف معاف'):await w_remove_exempt_reply(DICS,tuid)
                                            elif pfx.startswith('حذف کیل'):await w_remove_kill_reply(DICS,tuid)
                                            elif pfx.startswith('برکناری'):await w_demote_admin_reply(DICS,tuid)
                                            elif pfx.startswith('ارتقا'):await w_promote_admin_reply(DICS,tuid)
                                            elif pfx.startswith('رفع محدودیت'):await w_unban_reply(DICS,tuid)
                                            elif pfx.startswith('اخطار'):await w_warning_reply(DICS,tuid)
                                            elif pfx.startswith('حذف اخطار'):await w_remove_warning_reply(DICS,tuid)
                                            elif pfx.startswith('امار'):await w_status_reply(DICS,tuid)
                                            elif pfx.startswith('اخراج'):await w_kick_reply(DICS,tuid)
                                            elif pfx.startswith('حذف میوت'):await w_unmute_reply(DICS,tuid)
                                        ResultSend = True
                                    else:
                                        await send_message(DICS,tx(f"کاربر یافت نشد. {okicon}",2),message_id)
                                        ResultSend = True
                                    break
                            if not is_id_command:
                                match wordCount:
                                    case 1:
                                        if command.startswith('یادداشت'):
                                            num = command[7:].strip()
                                            try:num = int(num)
                                            except:num = -1
                                            rems = GROUP['remmember']
                                            if num < 0 or num >= len(rems):
                                                await send_message(DICS,tx(f"یادداشتی با این کد وجود ندارد. {okicon}",2),message_id)
                                            else:
                                                rem = rems[num]
                                                rem_text = rem['text']
                                                rem_date = rem['date']
                                                mess = tx("یادداشت 「 💬 」 ",4)
                                                now = jdatetime.datetime.fromtimestamp(utils.get_iran_timestamp())
                                                mess += tx(f"تاریخ : {now.strftime('%H:%M:%S')} ⌯ {now.weekday()} ⌯ {now.year}-{now.month}-{now.day}",2)
                                                mess += '\n─┅━━━━━━━┅─\n'
                                                rem_dt = jdatetime.datetime.fromtimestamp(rem_date)
                                                time_pass_val = utils.get_iran_timestamp() - rem_date
                                                str_time_pass = time_pass(time_pass_val)
                                                mess += tx(f"کد「{num}」⌯ {str_time_pass} پیش")
                                                mess += tx(f"{rem_dt.strftime('%H:%M:%S')} ⌯ {rem_dt.weekday()} ⌯ {rem_dt.year}-{rem_dt.month}-{rem_dt.day}")
                                                mess += tx(rem_text)
                                                mess += '\n'
                                                await send_message(DICS,mess,message_id)
                                            ResultSend = True
                                        elif command.startswith('Sleep'):
                                            secs = command[5:].strip()
                                            try:secs = int(secs)
                                            except:secs = 10
                                            if secs > 60:secs = 60
                                            elif secs < 0:secs = 1
                                            await send_message(DICS,tx(f"sleeping mode {secs} {okicon}",2),message_id)
                                            await asyncio.sleep(secs)
                                            ResultSend = True
                                    case 2 | 3:
                                        if command.startswith('جوین اجباری ') and command.split()[-1] not in TOGGLE_ON + TOGGLE_OFF:
                                            arg = command[12:].strip()
                                            channel_id = False
                                            channel_name = arg
                                            name,is_invite = sputils.parse_username(arg)
                                            try:
                                                if is_invite:
                                                    result = await client(functions.messages.CheckChatInviteRequest(name))
                                                    if not getattr(result,'chat',None):
                                                        result = await client(functions.messages.ImportChatInviteRequest(name))
                                                        channel_id = sputils.get_peer_id(result.chats[0])
                                                    else:channel_id = sputils.get_peer_id(result.chat)
                                                elif name:
                                                    channel_id = await client.get_peer_id(name)
                                                    if channel_id > 0:channel_id = False
                                            except Exception as e:print('خطا در جوین اجباری:',e)
                                            if channel_id:
                                                GROUP['channels'][channel_name] = channel_id
                                                await send_message(DICS,tx(f"به لیست جوین اجباری اضافه شد. {okicon}",2),message_id)
                                            else:
                                                await send_message(DICS,tx(f"نامعتبر است. {okicon}",2),message_id)
                                            ResultSend = True
                                        elif command.startswith('حذف جوین اجباری'):
                                            arg = command[15:].strip()
                                            if arg in GROUP['channels']:
                                                GROUP['channels'].pop(arg)
                                                await send_message(DICS,tx(f"از لیست جوین اجباری حذف شد. {okicon}",2),message_id)
                                            else:
                                                await send_message(DICS,tx(f"در لیست جوین اجباری یافت نشد. {okicon}",2),message_id)
                                            ResultSend = True
                                        elif command.startswith('بهینه سازی'):
                                            lims = command[10:].strip()
                                            try:lims = int(lims)
                                            except:lims = 10
                                            if lims < 0:lims = 10
                                            ckey = str(chat_id)
                                            if ckey in USERS:
                                                deleting = []
                                                all_msgs = 0
                                                user_count = 0
                                                for user_id in list(USERS[ckey].keys()):
                                                    try:
                                                        if int(user_id) == CREATOR or int(user_id) == CODER:continue
                                                        user = USERS[ckey][user_id]
                                                        mes = user[0]
                                                        war = user[1]
                                                        state = mes - war
                                                        if state <= lims:
                                                            all_msgs += mes
                                                            user_count += 1
                                                            deleting.append(user_id)
                                                    except:pass
                                                for user_id in deleting:
                                                    USERS[ckey].pop(user_id)
                                                await send_message(DICS,tx(f"کاربران با پیام کمتر از {lims} پاکسازی شدند. {okicon}\nمجموعا {all_msgs} پیام و {user_count} کاربر حذف شد. {okicon}",2),message_id)
                                            else:
                                                await send_message(DICS,tx(f"کاربری برای بهینه سازی وجود ندارد. {okicon}",2),message_id)
                                            ResultSend = True
                                        elif command.startswith('حذف یادداشت'):
                                            num = command[11:].strip()
                                            try:num = int(num)
                                            except:num = -1
                                            rems = GROUP['remmember']
                                            if num < 0 or num >= len(rems):
                                                await send_message(DICS,tx(f"یادداشتی با این کد وجود ندارد. {okicon}",2),message_id)
                                            else:
                                                rems.pop(num)
                                                await send_message(DICS,tx(f"یادداشت با موفقیت حذف شد. {okicon}",2),message_id)
                                            ResultSend = True
                                        elif command.startswith('حذف تایمر'):
                                            num = command[9:].strip()
                                            try:num = int(num)
                                            except:num = -1
                                            autos = GROUP['AUTOS']
                                            if num < 0 or num >= len(autos):
                                                await send_message(DICS,tx(f"تایمری با این کد وجود ندارد. {okicon}",2),message_id)
                                            else:
                                                autos.pop(num)
                                                await send_message(DICS,tx(f"تایمر با موفقیت حذف شد. {okicon}",2),message_id)
                                            ResultSend = True
                                        elif command.startswith('پاکسازی لیست'):
                                            xcomand = command[12:].strip()
                                            isok = False
                                            match xcomand:
                                                case 'سکوت':GROUP['silent_list'] = {};GROUP.pop('silent_until',None);isok = True
                                                case 'معاف':GROUP['exempt_list'] = {};isok = True
                                                case 'کیل':GROUP['black_list'] = {};isok = True
                                                case 'فیلتر':GROUP['filterlist'] = [];isok = True
                                                case 'کلید':GROUP['main_keys'] = ['ربات'];isok = True
                                                case 'تایمر':GROUP['AUTOS'] = [];isok = True
                                                case 'ادمین':
                                                    count = 0
                                                    for uid in list(GROUP['admins'].keys()):
                                                        await set_rights(chat_id,int(uid),is_admin=False)
                                                        GROUP['admins'].pop(uid)
                                                        count += 1
                                                    if count == 0:
                                                        await send_message(DICS,tx(f"لیست ادمین خالی است. {okicon}",2),message_id)
                                                    else:
                                                        await send_message(DICS,tx(f"لیست ادمین پاکسازی شد. 「 {count} ادمین 」 {okicon}",2),message_id)
                                                    ResultSend = True
                                                case 'جوین اجباری':GROUP['channels'] = {};isok = True
                                                case 'یادداشت':GROUP['remmember'] = [];isok = True
                                            if isok:
                                                await send_message(DICS,tx(f"لیست {xcomand} با موفقیت پاکسازی شد. {okicon}",2),message_id)
                                                ResultSend = True

                                if not ResultSend and wordCount <= 4 and not command.startswith('تنظیم اخطار'):
                                    toggle_cmd, toggle_state, is_order, is_on = '','',False,False
                                    turn_on_words = TOGGLE_ON
                                    turn_off_words = TOGGLE_OFF
                                    for w in turn_on_words:
                                        if w in command:
                                            toggle_cmd, toggle_state = command.replace(w,'').strip(), w
                                            is_on = True
                                            break
                                    for w in turn_off_words:
                                        if w in command:
                                            toggle_cmd, toggle_state = command.replace(w,'').strip(), w
                                            is_on = False
                                            break
                                    if toggle_cmd and toggle_cmd.startswith('دستور '):
                                        toggle_cmd = toggle_cmd.replace('دستور','').strip()
                                        is_order = True
                                    if toggle_cmd:
                                        toggle_cmd = toggle_cmd.strip()
                                        if toggle_cmd in Listkeys and is_order:
                                            can_toggle = True
                                            if TIP <= 3 and int(SETTING_KEYS[17]) == 0:can_toggle = False
                                            if can_toggle:
                                                key_idx = int(Listkeys[toggle_cmd])
                                                ORD_KEYS[key_idx] = str(int(is_on))
                                                GROUP['keys'] = ''.join(ORD_KEYS)
                                                await send_message(DICS,tx(f"دستور {toggle_cmd} {toggle_state} است. {okicon}",2),message_id)
                                                ResultSend = True
                                        elif not is_order:
                                            match toggle_cmd:
                                                case 'ضدفش' | 'ضد فش':
                                                    if is_on:
                                                        for bad_word in LISTFILTERPRO:
                                                            if bad_word not in GROUP['filterlist']:
                                                                GROUP['filterlist'].append(bad_word)
                                                        locks_list = list(GROUP['locks'])
                                                        locks_list[15] = '0'
                                                        GROUP['locks'] = ''.join(locks_list)
                                                    else:
                                                        locks_list = list(GROUP['locks'])
                                                        locks_list[15] = '1'
                                                        GROUP['locks'] = ''.join(locks_list)
                                                    await send_message(DICS,tx(f"{toggle_cmd} {toggle_state} است. {okicon}",2),message_id)
                                                    ResultSend = True
                                                case 'سرگرمی':
                                                    if TIP >= 4:
                                                        fun_commands = ['تاس','عدد شانسی','سکه','جوک','چالش','بیو','فکت','اعتراف','دانستنی','داستان','تکست','گنگ','فونت','پروفایل','بکگراند','انگیزشی','ذکر','والپیپر','پروکسی','فتوگرافی','دقت','حق','پ ن پ','سخنگو','ترجمه','افکت','ارز']
                                                        for fun_cmd in fun_commands:
                                                            if fun_cmd in Listkeys:
                                                                key_idx = int(Listkeys[fun_cmd])
                                                                ORD_KEYS[key_idx] = str(int(is_on))
                                                        GROUP['keys'] = ''.join(ORD_KEYS)
                                                        await send_message(DICS,tx(f"{toggle_cmd} {toggle_state} است. {okicon}",2),message_id)
                                                    else:
                                                        await send_message(DICS,tx(f"دسترسی تغییر این بخش را ندارید. {okicon}",2),message_id)
                                                    ResultSend = True
                                                case 'سخنگو با ادب' | 'سخنگو باادب' | 'سخنگو بی ادب' | 'سخنگو بی‌ادب':
                                                    if TIP >= 4:
                                                        if toggle_cmd in ('سخنگو بی ادب','سخنگو بی‌ادب'):
                                                            if is_on:
                                                                utils.handle_text_file(text_input='rude')
                                                                textapi.typespeak = 'rude'
                                                            else:
                                                                utils.handle_text_file(text_input='polit')
                                                                textapi.typespeak = 'polit'
                                                        else:
                                                            if is_on:
                                                                utils.handle_text_file(text_input='polit')
                                                                textapi.typespeak = 'polit'
                                                            else:
                                                                utils.handle_text_file(text_input='rude')
                                                                textapi.typespeak = 'rude'
                                                        await send_message(DICS,tx(f"{toggle_cmd} {toggle_state} است. {okicon}",2),message_id)
                                                    else:
                                                        await send_message(DICS,tx(f"دسترسی تغییر این بخش را ندارید. {okicon}",2),message_id)
                                                    ResultSend = True
                                                case 'گپ' | 'گروه':
                                                    try:
                                                        await client.edit_permissions(chat_id,send_messages=is_on)
                                                        await send_message(DICS,tx(f"{toggle_cmd} {toggle_state} است. {okicon}",2),message_id)
                                                    except:
                                                        await send_message(DICS,tx(f"{toggle_cmd} {toggle_state} نشد. {okicon}",2),message_id)
                                                    ResultSend = True
                                                case _:
                                                    if toggle_cmd in Listlocks:
                                                        can_toggle = True
                                                        if TIP <= 3 and int(SETTING_KEYS[18]) == 0:can_toggle = False
                                                        if can_toggle:
                                                            key_idx = int(Listlocks[toggle_cmd])
                                                            LOCKS_KEYS[key_idx] = str(int(is_on))
                                                            GROUP['locks'] = ''.join(LOCKS_KEYS)
                                                            await send_message(DICS,tx(f"{toggle_cmd} {toggle_state} است. {okicon}",2),message_id)
                                                            ResultSend = True
                                                    elif toggle_cmd in Listset:
                                                        can_toggle = True
                                                        if TIP <= 3 and int(SETTING_KEYS[16]) == 0:can_toggle = False
                                                        if can_toggle:
                                                            if toggle_cmd == 'تنظیم دستورات' and TIP <= 2:
                                                                can_toggle = False
                                                                await send_message(DICS,tx(f"دسترسی تغییر این بخش را ندارید. {okicon}",2),message_id)
                                                            elif toggle_cmd == 'تنظیم محدودیت' and TIP <= 2:
                                                                can_toggle = False
                                                                await send_message(DICS,tx(f"دسترسی تغییر این بخش را ندارید. {okicon}",2),message_id)
                                                            if can_toggle:
                                                                key_idx = int(Listset[toggle_cmd])
                                                                SETTING_KEYS[key_idx] = str(int(is_on))
                                                                GROUP['setting'] = ''.join(SETTING_KEYS)
                                                                await send_message(DICS,tx(f"{toggle_cmd} {toggle_state} است. {okicon}",2),message_id)
                                                                ResultSend = True
                                                                if toggle_cmd == 'حذف خودکار':
                                                                    auto_timer = 60
                                                                    auto_commands = ['حذف پیام مدیریتی-']
                                                                    updated_autos = []
                                                                    for auto_step in GROUP['AUTOS']:
                                                                        new_commands = [c for c in auto_step.get('COMMANDS',[]) if c not in auto_commands]
                                                                        if new_commands:
                                                                            auto_step['COMMANDS'] = new_commands
                                                                            updated_autos.append(auto_step)
                                                                        elif auto_step.get('PERTIME',{}).get('per') != auto_timer:
                                                                            updated_autos.append(auto_step)
                                                                    GROUP['AUTOS'] = updated_autos
                                                                    if is_on:
                                                                        GROUP['AUTOS'].append({
                                                                            'TYPE':'pertime',
                                                                            'PERTIME':{'old':utils.get_iran_timestamp(),'per':auto_timer},
                                                                            'COMMANDS':auto_commands,
                                                                            'ID_SENDER':sender_id,
                                                                        })
                                                                    else:
                                                                        gid = str(chat_id)
                                                                        if gid in Stms:Stms[gid] = []
                                                                elif toggle_cmd == 'ضد تبچی' and is_on:
                                                                    try:
                                                                        await client.edit_permissions(chat_id,send_messages=False)
                                                                        await send_message(DICS,tx(f"گپ بسته شد. {okicon}",2),message_id)
                                                                    except:
                                                                        await send_message(DICS,tx(f"گپ بسته نشد. {okicon}",2),message_id)
                                                                    invite_text = tx(f"برای چت کردن باید اد بشی. {okicon}",2)
                                                                    invite_text += tx(f"کد زیر رو در پی‌ وی ارسال کن تا ادمینت کنم. {okicon}",2)
                                                                    invite_text += '\n'
                                                                    invite_text += tx(f"#{group_code(chat_id)}")
                                                                    sent_msg = await client.send_message(chat_id,invite_text)
                                                                    if sent_msg and hasattr(sent_msg,'id'):
                                                                        try:await client.pin_message(chat_id,sent_msg.id)
                                                                        except:pass
                                                                        await send_message(DICS,tx(f"پیام عضویت پین شد. {okicon}",2),sent_msg.id)
                                                                elif toggle_cmd == 'ضد تبچی' and not is_on:
                                                                    try:
                                                                        await client.edit_permissions(chat_id,send_messages=True)
                                                                        await send_message(DICS,tx(f"گپ باز شد. {okicon}",2),message_id)
                                                                    except:
                                                                        await send_message(DICS,tx(f"گپ باز نشد. {okicon}",2),message_id)
                                                                elif toggle_cmd == 'جوین اجباری' and is_on:
                                                                    if len(GROUP['channels']) == 0:
                                                                        help_text = tx(f"عزیزم لطفا چنل یا گروهی تعریف کن تا کاربرارو مجبور به عضو شدن کنم. {okicon}")
                                                                        help_text += tx(f"و توجه داشته باش که من باید در این چنل یا گروه ها ادمین باشم تا بتونم چک کنم. {okicon}")
                                                                        help_text += '\n'
                                                                        help_text += tx("جوین اجباری @example",2)
                                                                        help_text += tx("جوین اجباری روشن / خاموش",2)
                                                                        help_text += tx("لیست جوین اجباری",2)
                                                                        help_text += tx("ریست جوین اجباری",2)
                                                                        help_text += tx("بررسی مجدد جوین اجباری",2)
                                                                        await client.send_message(chat_id,help_text)
                                                                elif toggle_cmd == 'سخنگو' and not is_on:
                                                                    gid = str(chat_id)
                                                                    if gid in Arms:Arms[gid] = []
                                                                elif toggle_cmd == 'ربات' and not is_on:
                                                                    gid = str(chat_id)
                                                                    if gid in Arms:Arms[gid] = []
                                                    elif toggle_cmd.startswith('بن ') or toggle_cmd.startswith('اخطار '):
                                                        parts = toggle_cmd.split(' ')
                                                        ban_type = parts[0]
                                                        lock_name = toggle_cmd.replace(ban_type,'').strip()
                                                        if lock_name in Listlocks:
                                                            if ban_type == 'بن':
                                                                locks_ban_list = list(GROUP['locks_ban'])
                                                                locks_ban_list[Listlocks[lock_name]] = str(int(is_on))
                                                                GROUP['locks_ban'] = ''.join(locks_ban_list)
                                                                await send_message(DICS,tx(f"{toggle_cmd} {toggle_state} است. {okicon}",2),message_id)
                                                                ResultSend = True
                                                            elif ban_type == 'اخطار':
                                                                locks_warning_show_list = list(GROUP['locks_warning_show'])
                                                                locks_warning_show_list[Listlocks[lock_name]] = str(int(is_on))
                                                                GROUP['locks_warning_show'] = ''.join(locks_warning_show_list)
                                                                await send_message(DICS,tx(f"{toggle_cmd} {toggle_state} است. {okicon}",2),message_id)
                                                                ResultSend = True

                                if not ResultSend and command.startswith('تنظیم ') and wordCount <= 4:
                                    setting_arg = command.replace('تنظیم','').strip()
                                    if setting_arg.startswith('اخطار'):
                                        is_done = False
                                        warn_arg = setting_arg.replace('اخطار','').strip()
                                        parts = warn_arg.split(' ')
                                        if len(parts) > 1:parts.reverse()
                                        count_str = parts[0]
                                        lock_name = warn_arg.replace(count_str,'').strip()
                                        is_count = False
                                        try:warn_count,is_count = int(count_str),True
                                        except:pass
                                        if is_count:
                                            if len(lock_name) > 0:
                                                if lock_name in Listlocks:
                                                    key_idx = Listlocks[lock_name]
                                                    locks_warning_list = list(GROUP['locks_warning'])
                                                    if warn_count >= 10:warn_count = 9
                                                    elif warn_count <= 0:warn_count = 0
                                                    locks_warning_list[key_idx] = str(warn_count)
                                                    GROUP['locks_warning'] = ''.join(locks_warning_list)
                                                    is_done = True
                                                else:
                                                    await send_message(DICS,tx(f"قفل مورد نظر یافت نشد. {okicon}",2),message_id)
                                                    ResultSend = True
                                            else:
                                                if warn_count > 100:warn_count = 100
                                                elif warn_count <= 0:warn_count = 0
                                                GROUP['warnning'] = warn_count
                                                is_done = True
                                            if is_done:
                                                await send_message(DICS,tx(f"{setting_arg} تنظیم شد. {okicon}",2),message_id)
                                                ResultSend = True
                                    elif setting_arg.startswith('فونت'):
                                        font_name = setting_arg.replace('فونت','').strip()
                                        if font_name in Fonts_text:
                                            GROUP['types']['font'] = Fonts_text[font_name]
                                            await send_message(DICS,tx(f"{setting_arg} تنظیم شد. {okicon}",2),message_id)
                                            ResultSend = True
                                        else:
                                            await send_message(DICS,tx(f"فونت مورد نظر یافت نشد. {okicon}",2),message_id)
                                            ResultSend = True
                                    elif setting_arg.startswith('شکل'):
                                        shape_name = setting_arg.replace('شکل','').strip()
                                        if shape_name in Types_text:
                                            GROUP['types']['type'] = Types_text[shape_name]
                                            await send_message(DICS,tx(f"{setting_arg} تنظیم شد. {okicon}",2),message_id)
                                            ResultSend = True
                                        else:
                                            await send_message(DICS,tx(f"شکل مورد نظر یافت نشد. {okicon}",2),message_id)
                                            ResultSend = True
                                    elif setting_arg.startswith('علامت'):
                                        symbol = setting_arg.replace('علامت','').strip()
                                        GROUP['types']['ok'] = symbol[:4] if symbol else '✧'
                                        await send_message(DICS,tx(f"{setting_arg} تنظیم شد. {okicon}",2),message_id)
                                        ResultSend = True
                    if TIP >= 2 and not ResultSend:
                        if is_reply_message and command.startswith('ترجمه'):
                            isok = 1 if TIP >= 4 else int(ORD_KEYS[Listkeys['ترجمه']])
                            if isok:
                                target = command[5:].strip()
                                tr_text = None
                                try:
                                    rmsg = await client.get_messages(chat_id,ids=is_reply_message)
                                    if rmsg and rmsg.message:tr_text = rmsg.message
                                except:pass
                                if not tr_text:
                                    await send_message(DICS,tx(f"متنی برای ترجمه یافت نشد. {okicon}",2),message_id)
                                else:
                                    lang_code,lang_name = 'fa','فارسی'
                                    if target:
                                        for lang in LANGUAGES:
                                            if target in lang:lang_code,lang_name = lang[2],lang[0];break
                                    mess = tx(f"ترجمه ناموفق بود. {okicon}",2)
                                    try:
                                        data = await translate_text(tr_text,lang_code)
                                        if data and 'sentences' in data:
                                            translations = [s['trans'] for s in data['sentences'] if 'trans' in s]
                                            if translations:
                                                mess = tx(f"ترجمه به {lang_name}",4) + '\n─┅━━━━━━━┅─\n'
                                                mess += '\n'.join(translations)
                                                if 'dict' in data and len(data['dict']) > 0:
                                                    mess += '\n' + tx("پیشنهادات",4)
                                                    for entry in data['dict'][0].get('terms',[]):mess += tx(f"• {entry}")
                                    except:pass
                                    await send_message(DICS,mess,message_id)
                                ResultSend = True
                        elif TIP>=2 and ' !!' in command:
                            isok = 1 if TIP >= 4 else int(ORD_KEYS[Listkeys['سخنگو']])
                            if isok:
                                tip = str(chat_id)
                                parts = command.split(' !!')
                                spk_key = False
                                spk_ans = []
                                for part in parts:
                                    part = part.strip()
                                    if not part:continue
                                    if not spk_key:spk_key = part
                                    else:spk_ans.append(part)
                                if not spk_key:
                                    await send_message(DICS,tx(f"کلیدواژه‌ای مشخص نشده. {okicon}",2),message_id)
                                else:
                                    if tip not in SPK:SPK[tip] = {}
                                    speak = SPK[tip]
                                    if len(spk_ans) <= 0:
                                        if spk_key in speak:
                                            cnt = str(len(speak[spk_key]))
                                            SPK[tip].pop(spk_key)
                                            save_spk()
                                            await send_message(DICS,tx(f"「 {spk_key} 」 با {cnt} کلمه حذف شد. {okicon}",2),message_id)
                                        else:
                                            await send_message(DICS,tx(f"کلیدواژه « {spk_key} » یافت نشد. {okicon}",2),message_id)
                                    elif spk_key in speak:
                                        cnt = 0
                                        for de in spk_ans:
                                            for step in list(speak[spk_key]):
                                                if isinstance(step,dict) and step.get('answer') == de:
                                                    speak[spk_key].remove(step);cnt += 1
                                        if cnt > 0:
                                            save_spk()
                                            await send_message(DICS,tx(f"{cnt} کلمه از 「 {spk_key} 」 حذف شد. {okicon}",2),message_id)
                                        else:
                                            await send_message(DICS,tx(f"کلمه‌ای برای حذف یافت نشد. {okicon}",2),message_id)
                                    else:
                                        await send_message(DICS,tx(f"کلیدواژه « {spk_key} » یافت نشد. {okicon}",2),message_id)
                                ResultSend = True
                        elif command.startswith('! ') and command[2:].strip():
                            isok = 1 if TIP >= 4 else int(ORD_KEYS[Listkeys['سخنگو']])
                            if isok:
                                search = command[2:].strip()
                                mess = tx("نتایج جستجو",4)
                                empty = True
                                for tip_ans in [str(chat_id)]:
                                    if tip_ans not in SPK:continue
                                    speak = SPK[tip_ans]
                                    for word in speak:
                                        if search in word or word in search:
                                            empty = False
                                            mess += '\n' + tx(f"کلیدواژه : {word}",2) + '\n'
                                            for step in speak[word]:
                                                if isinstance(step,dict):
                                                    if 'answer' in step:mess += tx(step['answer'])
                                                    if 'actions' in step and step['actions']:
                                                        mess += tx(' > '.join(step['actions']),4)
                                            mess += '\n'
                                if empty:mess = tx(f"لغتی یافت نشد. {okicon}",2)
                                await send_message(DICS,mess,message_id)
                                ResultSend = True
                        elif TIP>=2 and ' !' in command and command.split('!',1)[1].strip(' !'):
                            isok = 1 if TIP >= 4 else int(ORD_KEYS[Listkeys['سخنگو']])
                            if isok:
                                tip = str(chat_id)
                                steps = command.split('!')
                                iskey,isadded,spk_key = False,False,False
                                if tip not in SPK:SPK[tip] = {}
                                speak = SPK[tip]
                                for step in steps:
                                    if len(step) <= 0:continue
                                    if not iskey:
                                        spk_key = step.replace('آ','ا').strip()
                                        iskey = True
                                    else:
                                        step = step.replace('آ','ا').strip()
                                        if spk_key not in speak:speak[spk_key] = []
                                        child = {}
                                        if len(step) > 0:child['answer'] = step
                                        speak[spk_key].append(child)
                                        isadded = True
                                if isadded:
                                    save_spk()
                                    await send_message(DICS,tx(f"یاد گرفتم. {okicon}",2),message_id)
                                else:
                                    await send_message(DICS,tx(f"چیزی برای یادگیری نیست. {okicon}",2),message_id)
                                ResultSend = True
                        elif command.startswith('/') and command[1:].strip():
                            isok = 1 if TIP >= 4 else int(ORD_KEYS[Listkeys['/']])
                            if isok:
                                ai_text = command[1:].strip()
                                if not ai_text and is_reply_message:
                                    try:
                                        rmsg = await client.get_messages(chat_id,ids=is_reply_message)
                                        if rmsg and rmsg.message:ai_text = rmsg.message
                                    except:pass
                                if not ai_text:
                                    await send_message(DICS,tx(f"متنی برای پاسخگویی وجود ندارد. {okicon}",2),message_id)
                                else:
                                    mess = tx(f"دریافت پاسخ ناموفق بود. {okicon}",2)
                                    try:
                                        data = (await asyncio.to_thread(requests.get,'https://api-free.ir/api/chat.php',params={'text':ai_text},timeout=30)).json()
                                        if data.get('result'):mess = data['result']
                                    except:pass
                                    await send_message(DICS,mess,message_id)
                                ResultSend = True
                        elif command.startswith('ثبت یادداشت'):
                            isok = 1 if TIP >= 4 else int(ORD_KEYS[Listkeys['ثبت یادداشت']])
                            if isok:
                                note_text = command[10:].strip()
                                if not note_text:
                                    await send_message(DICS,tx(f"یادداشتی نوشته نشده. {okicon}",2),message_id)
                                else:
                                    GROUP['remmember'].append({'text':note_text,'date':utils.get_iran_timestamp()})
                                    await send_message(DICS,tx(f"یادداشت با موفقیت ثبت شد. {okicon}",2),message_id)
                                ResultSend = True

                        elif command.startswith('تایمر '):
                            isok = 1 if TIP >= 4 else int(ORD_KEYS[Listkeys['تایمر']])
                            if isok:
                                local = command[6:].strip()
                                lines = local.split('\n')
                                first,timer_val,type_timer,is_loop,loop_mung = True,False,False,True,False
                                commands_auto = []
                                for line in lines:
                                    if first:
                                        is_loop = True
                                        if '-' in line:
                                            line = line.split('-')
                                            is_loop = False
                                            loop_mung = line[1].strip()
                                            loop_mung = int(loop_mung) if loop_mung.isdecimal() else 1
                                            line = line[0].strip()
                                        if re.fullmatch(r'\s*\d+\s*:\s*\d+\s*',line):
                                            steps = line.split(':')
                                            hour = int(steps[0].strip())
                                            if hour >= 24:hour = 23
                                            if hour < 0:hour = 0
                                            minute = int(steps[1].strip())
                                            if minute >= 60:minute = 59
                                            if minute < 0:minute = 0
                                            type_timer = 'intime'
                                        elif line.isnumeric():
                                            timer_val = int(line.strip())
                                            if timer_val < 5:timer_val = 5
                                            type_timer = 'pertime'
                                        else:
                                            timer_val = 0
                                            elms = {'قرن':3110400000,'سال':31104000,'ماه':2592000,'هفته':604800,'روز':86400,'ساعت':3600,'دقیقه':60,'ثانیه':1}
                                            for step in line.split('و '):
                                                getit = False
                                                for elm in elms:
                                                    if getit:break
                                                    if elm in step:
                                                        mung = step.replace(elm,'').strip()
                                                        if mung.isnumeric():timer_val = timer_val + (int(mung) * elms[elm]);getit = True
                                                if not getit:
                                                    step = step.strip()
                                                    if step.isnumeric():timer_val = timer_val + int(step.strip())
                                            if timer_val < 5:timer_val = 5
                                            type_timer = 'pertime'
                                        first = False
                                        continue
                                    if line.endswith('+'):line = line[:-1] + '-'
                                    line = str(line.strip())
                                    if len(line) > 0:commands_auto.append(line)
                                if len(commands_auto) > 0 and type_timer:
                                    step = {'TYPE':type_timer,'COMMANDS':commands_auto,'ID_SENDER':sender_id,'is_loop':is_loop}
                                    if type_timer == 'pertime':
                                        step['PERTIME'] = {'old':utils.get_iran_timestamp(),'per':int(timer_val)}
                                    elif type_timer == 'intime':
                                        step['INTIME'] = {'hour':int(hour),'minute':int(minute),'day':0}
                                    if not is_loop:
                                        step['loop_mung'] = loop_mung
                                        step['loop_mung_use'] = 0
                                    GROUP['AUTOS'].append(step)
                                    await send_message(DICS,tx(f"تایمر با موفقیت تنظیم شد. {okicon}",2),message_id)
                                else:
                                    await send_message(DICS,tx(f"تایمر نامعتبر است. {okicon}",2),message_id)
                                ResultSend = True

                        elif command.startswith('نجوا '):
                            isok = 1 if TIP >= 4 else int(ORD_KEYS[Listkeys['نجوا']])
                            if isok:
                                nj_cmd = command.replace('\\n','\n')
                                target_text = nj_cmd[4:].strip()
                                target_ids = []
                                for step in (nj_cmd.split('\n')[0]).split(' '):
                                    step = step.strip()
                                    if not step:continue
                                    if step.startswith('@'):
                                        try:
                                            ent = await client.get_entity(step[1:])
                                            if ent:
                                                target_ids.append(ent.id)
                                                target_text = (target_text.split(step,1)[1]).strip()
                                        except:pass
                                    else:
                                        try:
                                            uid = int(step)
                                            target_ids.append(uid)
                                            target_text = (target_text.split(step,1)[1]).strip()
                                        except:pass
                                if len(target_ids) > 0 and len(target_text) > 0:
                                    for target_id in target_ids:
                                        try:await client.send_message(target_id,target_text)
                                        except:pass
                                        await asyncio.sleep(0.5)
                                    await send_message(DICS,tx(f"نجوا ارسال شد. {okicon}",2),message_id)
                                else:
                                    await send_message(DICS,tx(f"نشانی یا متن نامعتبر است. {okicon}",2),message_id)
                                ResultSend = True

                        elif command.startswith('فیلتر '):
                            isok = 1 if TIP >= 4 else int(ORD_KEYS[Listkeys['فیلتر']])
                            if isok:
                                word = command[5:].strip()
                                if len(word) > 0:
                                    if word in GROUP['filterlist']:
                                        await send_message(DICS,tx(f"کلمه {font_filter(word)} قبلا فیلتر شده. {okicon}",2),message_id)
                                    else:
                                        GROUP['filterlist'].append(word)
                                        await send_message(DICS,tx(f"کلمه {font_filter(word)} فیلتر شد. {okicon}",2),message_id)
                                ResultSend = True

                        elif command.startswith('حذف فیلتر '):
                            isok = 1 if TIP >= 4 else int(ORD_KEYS[Listkeys['حذف فیلتر']])
                            if isok:
                                word = command[9:].strip()
                                if len(word) > 0:
                                    if word in GROUP['filterlist']:
                                        GROUP['filterlist'].remove(word)
                                        await send_message(DICS,tx(f"کلمه {word} از فیلتر حذف شد. {okicon}",2),message_id)
                                    else:
                                        await send_message(DICS,tx(f"کلمه {word} در لیست فیلتر نیست. {okicon}",2),message_id)
                                ResultSend = True

                        elif command.startswith('فونت '):
                            isok = 1 if TIP >= 4 else int(ORD_KEYS[Listkeys['فونت']])
                            if isok:
                                ft_text = None
                                if is_reply_message:
                                    try:
                                        rmsg = await client.get_messages(chat_id,ids=is_reply_message)
                                        if rmsg and rmsg.message:ft_text = rmsg.message
                                    except:pass
                                if not ft_text:ft_text = command[4:].strip()
                                if not ft_text:
                                    await send_message(DICS,tx(f"متنی برای فونت وجود ندارد. {okicon}",2),message_id)
                                else:
                                    if not is_english_text(ft_text):
                                        try:
                                            translated = await translate_text(ft_text,'en')
                                            if translated and 'sentences' in translated:
                                                parts = [s['trans'] for s in translated['sentences'] if 'trans' in s]
                                                ft_text = ' '.join(parts) if parts else ft_text
                                        except:pass
                                    fonts = [font_shec(ft_text),font_lash(ft_text),font_kesh(ft_text),font_dots(ft_text),font_circle(ft_text),font_box(ft_text),font_stars(ft_text)]
                                    mess = tx("فونت",4)
                                    if len(ft_text) > 10:
                                        mess += tx(random.choice(fonts))
                                    else:
                                        for f in fonts:mess += tx(f)
                                    await send_message(DICS,mess,message_id)
                                ResultSend = True

                        elif command.startswith('ایدی عددی '):
                            isok = 1 if TIP >= 4 else int(ORD_KEYS[Listkeys['ایدی عددی']])
                            if isok:
                                target = command[10:].strip()
                                if not target:
                                    await send_message(DICS,tx(f"آیدی یا لینک وارد نشده. {okicon}",2),message_id)
                                else:
                                    if target.startswith('@'):target = target[1:]
                                    elif '://' in target:
                                        parts = target.split('/')
                                        if parts:target = parts[-1]
                                    mess = tx(f"دریافت اطلاعات ناموفق بود. {okicon}",2)
                                    try:
                                        ent = await client.get_entity(target)
                                        if ent:
                                            eid = ent.id
                                            if isinstance(ent,types.User):mess = tx(f"کاربر : {eid}",2)
                                            elif isinstance(ent,types.Channel):mess = tx(f"کانال : {eid}",2)
                                            elif isinstance(ent,types.Chat):mess = tx(f"گروه : {eid}",2)
                                            else:mess = tx(f"ایدی : {eid}",2)
                                    except:pass
                                    await send_message(DICS,mess,message_id)
                                ResultSend = True

                
                    if TIP >= 3 and not ResultSend:
                        if command.startswith('حذف '):
                            del_cmd,del_type = False,False
                            if command == 'حذف تمام پیام ها':
                                del_cmd,del_type = None,'delete_messages'
                            elif command == 'حذف پیام های ادیت شده':
                                del_cmd,del_type = None,'delete_edited_messages'
                            elif command == 'حذف پیام های رویداد':
                                del_cmd,del_type = None,'delete_event_messages'
                            elif command.startswith('حذف رویداد '):
                                del_cmd,del_type = command.replace('حذف رویداد','').strip(),'delete_event_messages'
                            elif command.startswith('حذف ادیت '):
                                del_cmd,del_type = command.replace('حذف ادیت','').strip(),'delete_edited_messages'
                            elif command.startswith('حذف '):
                                del_cmd,del_type = command.replace('حذف','').strip(),'delete_messages'
                            if del_type:
                                all_deleted,batch = 0,[]
                                async def flush_batch():
                                    nonlocal all_deleted
                                    ids = batch[:]
                                    batch.clear()
                                    await client.delete_messages(chat_id,ids)
                                    all_deleted += len(ids)
                                try:
                                    number = None if del_cmd is None else False
                                    target_ids_resolved = []
                                    target_ids = []
                                    if del_cmd is not None:
                                        for step in str(del_cmd).split(' '):
                                            if step.startswith('@'):target_ids.append(step)
                                            else:
                                                try:number = int(step)
                                                except:pass
                                    for target_id in target_ids:
                                        try:
                                            ent = await client.get_entity(target_id[1:] if target_id.startswith('@') else target_id)
                                            if ent:target_ids_resolved.append(ent.id)
                                        except:pass
                                    if number is False:
                                        await send_message(DICS,tx(f"تعداد پیام مشخص نیست. {okicon}",2),message_id)
                                    else:
                                        await send_message(DICS,tx(f"در حال پردازش ... {okicon}",2),message_id)
                                        async for msg in client.iter_messages(chat_id,limit=number):
                                            try:
                                                should_del = False
                                                if del_type == 'delete_messages':
                                                    if target_ids_resolved:
                                                        if msg.sender_id in target_ids_resolved:should_del = True
                                                    else:should_del = True
                                                elif del_type == 'delete_edited_messages':
                                                    if getattr(msg,'edit_date',None):
                                                        if target_ids_resolved:
                                                            if msg.sender_id in target_ids_resolved:should_del = True
                                                        else:should_del = True
                                                elif del_type == 'delete_event_messages':
                                                    if getattr(msg,'action',None):should_del = True
                                                if should_del:
                                                    batch.append(msg.id)
                                                    if len(batch) >= 100:await flush_batch()
                                            except Exception as e:print('خطا در حذف پیام:',e)
                                        if batch:await flush_batch()
                                        if all_deleted > 0:
                                            await send_message(DICS,tx(f"{str(all_deleted)} پیام با موفقیت حذف شد. {okicon}",2),message_id)
                                        else:
                                            await send_message(DICS,tx(f"هیچ پیامی   یافت نشد. {okicon}",2),message_id)
                                    ResultSend = True
                                except Exception as e:
                                    await send_message(DICS,tx(f"خطایی در پردازش رخ داد. {okicon}",2),message_id)
                                    ResultSend = True
                    if not ResultSend and TIP >= 0:
                
                        if TIP <= 3 and int(SETTING_KEYS[14]) and len(GROUP['channels']) > 0:
                            isok = await check_joining(client,chat_id,sender_id,GROUP['channels'],okicon)
                            if isok and isok is not True:
                                await send_message(DICS,isok,message_id)
                                ResultSend = True
                            elif isok is False:
                                ResultSend = True
                        if not ResultSend:
                            if is_reply_message and (command=='گزارش' or command.startswith('گزارش ')):
                                isok = 1 if TIP >= 4 else int(ORD_KEYS[Listkeys['گزارش']])
                                if isok:
                                    rep_mess = tx(f"کاربر شناسایی نشد. {okicon}",2)
                                    try:
                                        rmsg = await client.get_messages(chat_id,ids=is_reply_message)
                                        if rmsg and rmsg.sender_id:
                                            target_id = rmsg.sender_id
                                            inbox=GROUP.setdefault('open_reports',{})
                                            mid=str(is_reply_message)
                                            key=(chat_id,sender_id)
                                            failure=None
                                            if mid in inbox:failure='این گزارش در انتظار رسیدگی است.'
                                            elif len(inbox)>=50:failure='صف گزارش‌ها پر است.'
                                            elif time.monotonic()-report_times.get(key,-60)<30:failure='بین گزارش‌ها ۳۰ ثانیه فاصله بگذارید.'
                                            if failure:
                                                await send_message(DICS,failure,message_id)
                                                return True
                                            inbox[mid]=target_id
                                            if len(report_times)>=5000:report_times.pop(next(iter(report_times)))
                                            report_times[key]=time.monotonic()
                                            report_text = (rmsg.message or '')[:1200]
                                            reporter_name = await getname(client,sender_id)
                                            target_name = await getname(client,target_id)
                                            rep_text = tx(f"گزارش ارسالی #{mid} | گروه {chat_id} | {command[5:205]}",4)
                                            rep_text += '\n─┅━━━━━━━┅─\n'
                                            rep_text += tx(f"گزارش دهنده : {reporter_name}")
                                            rep_text += tx(f"ایدی : {sender_id}")
                                            rep_text += '\n'
                                            rep_text += tx(f"گزارش شده : {target_name}")
                                            rep_text += tx(f"ایدی : {target_id}")
                                            rep_text += tx(f"پیام : {report_text}")
                                            delivered=False
                                            for manager in {CREATOR,OWNER}-{None}:
                                                try:
                                                    await client.send_message(manager,rep_text,parse_mode=None)
                                                    delivered=True
                                                except Exception:pass
                                            rep_mess=f'گزارش شما ارسال شد. #{mid}' if delivered else f'گزارش #{mid} ثبت شد. ارسال خصوصی ناموفق بود.'
                                    except Exception as e:print('خطا در گزارش',e)

                                    await send_message(DICS,rep_mess,message_id)
                                    ResultSend = True
                            elif is_reply_message and command in list_command_users_reply_keys:
                                cmd_key = int(Listkeys.get(command,-1))
                                if cmd_key >= 0 and int(ORD_KEYS[cmd_key]) == 1:
                                    tuid = await resolvefromreply(client,msg)
                                    if tuid:
                                        fn = list_command_users_reply[command]
                                        await fn(DICS,tuid)
                                        ResultSend = True
                            elif command.startswith(('راهنما ','لیست دستورات ')):
                                await w_help(DICS)
                                ResultSend = True
                            elif command in list_command_users_keys:
                                cmd_key = int(Listkeys.get(command,-1))
                                if cmd_key >= 0 and int(ORD_KEYS[cmd_key]) == 1:
                                    fn = list_command_users[command]
                                    await fn(DICS)
                                    ResultSend = True

                    if not ResultSend and not has_timer and not is_edit:
                        await local_reply(DICS,command)

        except Exception:traceback.print_exc()


    try:
        saved = client.session.save()
        if saved:
            save_session(saved)
            print('Session saved to',SESSION_FILE)
        else:
            print('Session not saved (no auth key yet)')
    except Exception as e:
        print('Could not save session:', e)

    premium_commands = {*Listkeys,*list_command_owner,*list_command_owner_reply,*list_command_gold_reply,*list_command_fulladmins,
        *list_command_fulladmins_reply,*list_command_users,*list_command_users_reply}
    PREMIUM_PREFIXES = ('بن ','میوت ','اخطار ','سکوت ','کیل ','معاف ','اخراج ','فیلتر ','تایمر ','حذف ','تنظیم ','قفل ','گروه ','ضد ','جوین اجباری')

    async def unlock_member(uid,code):
        # کاربر جدید در حالت ضد تبچی با ارسال کد در پیوی اجازه نوشتن می‌گیرد
        okicon = ST['ok']
        for gid,GROUP in GROUPS.items():
            if not (GROUP['state'] and is_premium(GROUP) and int(GROUP['setting'][4]) and group_code(gid) == code):continue
            if str(uid) in GROUP['black_list'] or str(uid) in GROUP['silent_list']:break
            chat_id = int(gid)
            if not await is_member(chat_id,uid):return tx(f"اول عضو گروه شو و بعد کد را بفرست. {okicon}",2)
            if uid in [a.id async for a in client.iter_participants(chat_id,filter=types.ChannelParticipantsAdmins())]:return tx(f"از قبل دسترسی داری. {okicon}",2)
            if int(GROUP['setting'][14]):
                joined = await check_joining(client,chat_id,uid,GROUP['channels'],okicon,inpv=True)
                if joined is not True:return joined
            if await set_rights(chat_id,uid,is_admin=False,invite_users=True):return tx(f"انجام نشد؛ ربات در گروه دسترسی افزودن ادمین ندارد. {okicon}",2)
            return tx(f"تایید شد؛ حالا می‌توانی در گروه پیام بدهی. {okicon}",2)
        return tx(f"کد نامعتبر است. {okicon}",2)

    async def run_timer(chat_id,step):
        for line in list(step['COMMANDS']):
            # خط تایمر با «-» یا «+» پایانی یعنی اجرای بی‌صدا
            silent = line.endswith('-')
            msg = SimpleNamespace(message=line[:-1].strip() if silent else line,media=None,entities=None)
            event = SimpleNamespace(message=msg,input_chat=await client.get_input_entity(chat_id))
            await commands_colection(client,chat_id,step['ID_SENDER'],event,has_timer=True,silent=silent)

    def due_timers(GROUP,now,local=None):
        if local is None:local = jdatetime.datetime.fromtimestamp(now)
        due = []
        for step in list(GROUP['AUTOS']):
            if step['TYPE'] == 'pertime':
                if now - step['PERTIME']['old'] < step['PERTIME']['per']:continue
                step['PERTIME']['old'] = now
            else:
                clock = step['INTIME']
                if (local.hour,local.minute) != (clock['hour'],clock['minute']) or clock['day'] == local.toordinal():continue
                clock['day'] = local.toordinal()
            due.append(step)
            if not step.get('is_loop',True):
                step['loop_mung_use'] += 1
                if step['loop_mung_use'] >= step['loop_mung']:GROUP['AUTOS'].remove(step)
        return due

    async def announce_dungeons(now):
        for chat in arena.game.due(now):
            group=GROUPS.get(str(chat))
            if not group or not group['state'] or not group.get('games',True):continue
            if is_premium(group) and (group['setting'][0]=='0' or group['setting'][15]=='1' or community.locked(group,now)):continue
            if arena.game.boss(chat)['due']>now:continue
            with arena.game.sql:answer=arena.game.spawn(chat,now)
            await notify(str(chat),answer)

    async def timer_loop():
        running = set()
        next_game=0
        while True:
            await asyncio.sleep(5)
            now = utils.get_iran_timestamp()
            if now>=next_game:
                next_game=now+60
                try:await announce_dungeons(now)
                except Exception:traceback.print_exc()
            local_now = jdatetime.datetime.fromtimestamp(now)
            for gid,GROUP in list(GROUPS.items()):
                try:
                    if not GROUP['state']:continue
                    community.expire(GROUP,now)
                    if not GROUP['timeout']:continue
                    if now >= GROUP['timeout']:
                        await end_subscription(gid,GROUP,'انقضا')
                        await notify(gid,f"اشتراک ویژه گروه تمام شد؛ قابلیت‌های رایگان فعال می‌مانند. {BUY_TEXT}")
                        continue
                    if GROUP['timeout']-now<=86400 and GROUP.get('reminded')!=GROUP['timeout']:
                        GROUP['reminded']=GROUP['timeout']
                        await notify(gid,f'کمتر از یک روز تا پایان اشتراک مانده. {BUY_TEXT}')
                    for step in due_timers(GROUP,now,local_now):
                        task = asyncio.create_task(run_timer(int(gid),step))
                        running.add(task)
                        task.add_done_callback(running.discard)
                except Exception:traceback.print_exc()

    @client.on(events.ChatAction())
    async def action_handler(event):
        try:
            chat_id = event.chat_id
            gkey = str(chat_id)
            if (event.user_joined or event.user_added) and BOTID in (event.user_ids or []):
                await try_activate(chat_id,announce=True)
                return
            if gkey not in GROUPS or not GROUPS[gkey]['state']:return
            GROUP = GROUPS[gkey]
            setting = GROUP['setting']
            okicon = GROUP['types']['ok']
            action_msg = event.action_message
            message_id = action_msg.id if action_msg else None
            DICS = {
                'GROUP':GROUP,'chat_id':chat_id,'message_id':message_id,'okicon':okicon,
                'SETTING_KEYS':list(setting),'LOCKS_KEYS':list(GROUP['locks']),'ORD_KEYS':list(GROUP['keys']),
                'is_reply':None,'ismanag':False,'TIP':0,
                'OWNER':GROUP['owner'],'FULL_ADMINS':GROUP['full_admins'],'ADMINS':GROUP['admins'],
            }
            if not is_premium(GROUP):
                if event.user_left or event.user_kicked:
                    if event.user_id == BOTID:GROUP.update(state=False,left=True)
                elif (event.user_joined or event.user_added) and int(setting[7]) and GROUP['welcome']:
                    await send_message(DICS,format_msg(GROUP['welcome'],GROUP),message_id)
                return
            joined = joinusers.setdefault(gkey,[])

            if event.user_joined or event.user_added:
                welcome = False
                entrants=[u for u in event.user_ids or [] if u!=BOTID and getranknum(u,DICS)==0]
                community.arrivals(GROUP,entrants,joins.setdefault(chat_id,{}),utils.get_iran_timestamp())
                for uid in event.user_ids or []:
                    if uid == BOTID:continue
                    rank = getranknum(uid,DICS)
                    if rank <= 1 and str(uid) in GROUP['black_list']:
                        entry = GROUP['black_list'][str(uid)]
                        if await ban_member(chat_id,uid):
                            entry[1] = 0
                            mess = tx(f'کاربر {entry[0]} بدلیل وجود در لیست کیل مجددا حذف شد. {okicon}',2)
                            await send_message(DICS,mess,message_id,entities=await build_mention_entities(client,[(entry[0],uid)],mess,2))
                        continue
                    if int(GROUP['locks'][17]) == 0 and uid in joined and rank <= 1:
                        await warn_or_ban(DICS,uid,17,'جوین تکراری')
                        continue
                    if uid not in joined:joined.append(uid)
                    del joined[:-500]
                    GROUP['actions']['join' if event.user_joined else 'add'] += 1
                    welcome = True
                if GROUP.get("raid_until",0)<=utils.get_iran_timestamp() and welcome and int(setting[7]) and GROUP['welcome']:await send_message(DICS,format_msg(GROUP['welcome'],GROUP),message_id)

            elif event.user_left or event.user_kicked:
                uid = event.user_id
                if uid == BOTID:
                    GROUP.update(state=False,left=True)
                    return
                if event.user_left:GROUP['actions']['left'] += 1
                # بن‌های خود ربات در ban_member شمرده شده‌اند
                elif event._kicked_by != BOTID:GROUP['actions']['bans'] += 1
                if int(setting[8]) and GROUP['bye']:await send_message(DICS,format_msg(GROUP['bye'],GROUP),message_id)

            elif event.new_title:
                GROUP['name'] = event.new_title
                if int(setting[9]) and not event.created:await send_message(DICS,tx(f'اسم گروه به « {event.new_title} » تغییر کرد. {okicon}',2),message_id)

            elif event.new_photo:
                if int(setting[9]):await send_message(DICS,tx(f'عکس گروه تغییر کرد. {okicon}',2),message_id)

            elif event.new_pin and not event.unpin:
                if int(setting[9]):await send_message(DICS,tx(f'پیام پین شد. {okicon}',2),message_id)

            if int(setting[12]) == 0 and message_id:
                try:await client.delete_messages(chat_id,[message_id])
                except Exception as e:print('خطا در حذف پیام رویداد:',e)
        except Exception:traceback.print_exc()

    activating,next_check,full_notified = set(),{},set()

    async def try_activate(chat_id,announce=False):
        # هر گروهی که ربات در آن ادمین شود خودکار با نسخه رایگان فعال می‌شود
        gkey,now = str(chat_id),time.monotonic()
        if gkey in GROUPS and not GROUPS[gkey].get('left'):return
        if chat_id in activating or (not announce and now < next_check.get(chat_id,0)):return
        activating.add(chat_id)
        try:
            next_check.pop(chat_id,None)
            next_check[chat_id] = now + 60
            if len(next_check) > 1000:next_check.pop(next(iter(next_check)))
            rights = await client.get_permissions(chat_id,'me')
            if not (rights and rights.is_admin and rights.delete_messages):
                if announce:await client.send_message(chat_id,tx(f"سلام! برای فعال شدن، من را ادمین کنید و دسترسی حذف پیام بدهید. {ST['ok']}",2))
                return
            next_check.pop(chat_id,None)
            if gkey in GROUPS:
                GROUPS[gkey].update(state=True,left=False)
                await notify(gkey,"ربات دوباره در گروه فعال شد.")
            else:await activate_group(chat_id)
        finally:activating.discard(chat_id)

    async def activate_group(chat_id):
        if sum(1 for g in GROUPS.values() if g['state']) >= MAX_GROUPS:
            if chat_id not in full_notified:
                full_notified.add(chat_id)
                await client.send_message(chat_id,tx(f"ظرفیت ربات پر است. {ST['ok']}",2))
            return
        gkey = str(chat_id)
        GROUP = {
            'state':        True,
            'name':         (await client.get_entity(chat_id)).title,
            'date':         utils.get_iran_timestamp(),
            'locks':        ''.join('0' if i in (7,8,9) else '1' for i in range(35)),
            'locks_warning':'3'*35,
            'locks_warning_show':'1'*35,
            'locks_ban':    '1'*35,
            'keys':         '1'*90,
            'setting':      DEFAULT_SETTING,
            'welcome':      "+ به گپ 「 #اسم_گروه 」 خوش آمدی عزیزم ✦ ✧\n- بمونی برامون +×)\n\n◆ - » #زمان\n◇ - » #تاریخ",
            'bye':          'بای بای',
            'rols':         "◆ قوانین گپ 「 #اسم_گروه 」 به شرح زیر میباشد.\n\n» احترام به کاربران\n» احترام به عقاید و فرهنگ ها\n» ارسال نکردن تبلیغات\n» ممبر دزدی نکردن\n» اسپم و محتوای نامناسب ارسال نکردن",
            'baner':        '',
            'warnning':     3,
            'owner':        CREATOR,
            'admins':       {},
            'full_admins':  {},
            'silent_list':  {},
            'exempt_list':  {},
            'black_list':   {},
            'filterlist':   list(LISTFILTERPRO),
            'actions':      {'bans':0,'join':0,'add':0,'left':0},
            'types':        {'font':'natual','type':'natual','ok':'✧'},
            'type_messages':{},
            'messages':     0,
            'daily':        {},
            'weekly':       {},
            'monthly':      {},
            'timeout':      False,
            'AUTOS':        [],
            'channels':     {},
            'remmember':    [],
            'main_keys':    ['ربات'],
        }
        try:
            async for user in client.iter_participants(chat_id,filter=types.ChannelParticipantsAdmins()):
                if isinstance(getattr(user,'participant',None),(types.ChannelParticipantCreator,types.ChatParticipantCreator)) and user.id != BOTID:GROUP['owner'] = user.id
            GROUP['admins'] = await fetch_admins(chat_id,GROUP)
        except Exception as e:print('خطا در دریافت ادمین ها:',e)
        GROUPS[gkey] = GROUP
        USERS.setdefault(gkey,{})
        db.groups.flush()
        await client.send_message(chat_id,nots['active_group'])
        await client.send_message(chat_id,tx(f"نسخه رایگان فعال شد: حذف لینک، جواب به کلمات ساده، خوشامدگویی، لقب و مقام، گزارش، تاس و سرگرمی‌های پایه. {BUY_TEXT} {ST['ok']}",2))

    async def private_command(event,command):
        okicon = ST['ok']
        words = command.split()
        # مدیریت اشتراک و داده گروه‌ها فقط برای ادمین اصلی است
        if event.sender_id != CREATOR and (command in ('گروه ها','بکاپ','پنل') or command.startswith(('همگانی ','اشتراک ','قطع اشتراک '))):return
        if command.startswith(('صدور کد ','لغو کد ','سوابق اشتراک ')) or command=='گزارش فروش':
            if event.sender_id!=CREATOR:return
            try:
                if command=='گزارش فروش':
                    active=[g for g in GROUPS.values() if g['state']]
                    paid=[g for g in active if is_premium(g)]
                    near=sum(g['timeout']<=utils.get_iran_timestamp()+259200 for g in paid)
                    mess=f'فعال {len(active)} | ویژه {len(paid)} | رایگان {len(active)-len(paid)} | انقضا تا سه روز {near}'
                else:
                    g=GROUPS[words[2]]
                    if words[0]=='سوابق':mess='\n'.join(reversed(g.get('plan_history',[]))) or 'بدون سابقه'
                    else:
                        if words[0]=='لغو':
                            g.pop('voucher',None)
                            mess='کد لغو شد.'
                        else:mess=community.issue(g,words[2],int(words[3]))
                        community.log(g,CREATOR,command,'plan_history')
                        db.groups.flush()
            except (ValueError,KeyError,IndexError):mess='صدور کد شناسه_گروه ۳۰ | لغو کد شناسه_گروه'
        elif command == 'گروه ها':
            mess = tx("گروه ها",4)
            for gid,GROUP in GROUPS.items():
                mess += tx(f"{GROUP['name']} ({gid})\nوضعیت : {'فعال' if GROUP['state'] else 'غیرفعال'} | پیام : {GROUP['messages']} | اشتراک : {plan_text(GROUP)}")
            if not GROUPS:mess += tx("گروهی ثبت نشده است.")
        elif command.startswith(('اشتراک ','قطع اشتراک ')):
            try:
                if words[0] == 'قطع':await cancel_subscription(words[2])
                else:await subscribe(words[1],int(words[2]))
                mess = tx(f"{GROUPS[words[2] if words[0] == 'قطع' else words[1]]['name']} : {plan_text(GROUPS[words[2] if words[0] == 'قطع' else words[1]])}",2)
            except (IndexError,KeyError,ValueError):mess = tx("درست بنویسید: اشتراک آیدی_گروه 30 | قطع اشتراک آیدی_گروه",2)
        elif command == 'پنل':
            mess = tx(f"آدرس پنل: http://{panel_host}:{panel_port} | رمز در config.ini یا panel.txt روی سرور است." if panel_on else "پنل خاموش است.",2)
        elif command.startswith('همگانی '):
            sent = await broadcast(event.message.message.strip()[len('همگانی '):].strip())
            mess = tx(f"پیام به {sent} گروه ارسال شد. {okicon}",2)
        elif command == 'بکاپ':
            db.flush()
            await client.send_file(event.chat_id,[s.path for s in (db.groups,db.users,db.speak,db.blocked,arena.game)],force_document=True)
            return
        elif command.startswith(('@','https://','http://')):mess = await join_link(command,okicon)
        elif command in ('راهنما','لیست دستورات'):
            await w_help({'TIP':4,'chat_id':event.chat_id,'message_id':event.id})
            return
        else:return
        for chunk,_ in split_message(mess,None):await client.send_message(event.chat_id,chunk,parse_mode=None)

    greeted = set()

    @client.on(events.MessageEdited())
    @client.on(events.NewMessage())
    async def handler(event):
        try:
            chat_id,sender_id = event.chat_id,event.sender_id
            # پیام خود ربات و ادمین ناشناس/کانال متصل قابل اخطار و بن نیست
            if event.out or sender_id in (None,BOTID) or (event.is_group and sender_id == chat_id):return
            if db.blocked.get(str(sender_id)):return
            command = (event.message.message or '').replace('آ','ا').strip()
            is_edit = isinstance(event,events.MessageEdited.Event)
            if event.is_group:
                GROUP = GROUPS.get(str(chat_id))
                if (not GROUP or GROUP.get('left')) and not is_edit:await try_activate(chat_id,announce=command in ('شروع','فعال'))
                elif GROUP and GROUP['state'] and command == 'شروع' and not is_edit:
                    await client.send_message(chat_id,tx(f"ربات در این گروه فعال است. اشتراک: {plan_text(GROUP)}. {GROUP['types']['ok']}",2),reply_to=event.id)
                elif GROUP:await commands_colection(client,chat_id,sender_id,event)
            elif event.is_private and not is_edit:
                if command.startswith(('فعال‌سازی ','فعالسازی ','فعال سازی ')):
                    parts=command.replace('فعال سازی ','فعالسازی ',1).split()
                    g=GROUPS.get(parts[1]) if len(parts)==3 else None
                    days=community.redeem(g,parts[2]) if g and g['state'] else 0
                    if days:
                        community.log(g,'اشتراک','فعال‌سازی با کد','plan_history')
                        await subscribe(parts[1],days)
                        answer='فعال شد. '+plan_text(g)
                    else:answer='کد نامعتبر، مصرف‌شده یا منقضی است یا گروه فعال نیست.'
                    await client.send_message(chat_id,answer,parse_mode=None)
                elif command.startswith('#') and len(command)>1:
                    await client.send_message(chat_id,await unlock_member(sender_id,command[1:].strip()),reply_to=event.id)
                elif sender_id in (CREATOR,CODER):await private_command(event,command)
                elif sender_id not in greeted:
                    sender = await event.get_sender()
                    # به پیام رسمی سروش (کد ورود) و ربات‌ها جواب داده نمی‌شود
                    if not isinstance(sender,types.User) or sender.bot or sender.verified or sender.support:return
                    if len(greeted) >= 5000:greeted.clear()
                    greeted.add(sender_id)
                    await client.send_message(chat_id,tx(f"سلام! من را به گروهتان اضافه و ادمین کنید تا رایگان فعال شوم. {BUY_TEXT} {ST['ok']}",2),parse_mode=None)
        except Exception:traceback.print_exc()

    async def scan_groups():
        # نشست رشته‌ای هش گروه‌ها را نگه نمی‌دارد؛ بدون این، تایمر و پنل بعد از ری‌استارت گروه را پیدا نمی‌کنند
        async for dialog in client.iter_dialogs():
            chat = dialog.entity
            rights = getattr(chat,'admin_rights',None)
            if dialog.is_group and (getattr(chat,'creator',False) or (rights and rights.delete_messages)):
                try:await try_activate(dialog.id)
                except Exception as e:print(f'خطا در فعال‌سازی {dialog.id}:',e)

    try:client.loop.run_until_complete(scan_groups())
    except Exception as e:print('خطا در خواندن لیست گروه‌ها:',e)
    jobs = {client.loop.create_task(timer_loop())}

    # shortcut: شمارش زنده پنل جدا از broadcast() است تا متد اصلی دست نخورد؛ اگر پیشرفت داخل ربات هم لازم شد، همین شمارش به broadcast منتقل شود
    bcast = {'running':False,'done':False,'total':0,'sent':0,'failed':0,'current':'','errors':[]}
    async def panel_broadcast(text):
        if not text or bcast['running']:raise ValueError('text')
        targets = [(gid,G['name']) for gid,G in list(GROUPS.items()) if G['state']]
        bcast.update(running=True,done=False,total=len(targets),sent=0,failed=0,current='',errors=[])
        async def run_broadcast():
            try:
                for index,(gid,name) in enumerate(targets):
                    bcast['current'] = name
                    try:
                        await client.send_message(int(gid),text,parse_mode=None)
                        bcast['sent'] += 1
                    except Exception as e:
                        bcast['failed'] += 1
                        bcast['errors'].append({'name':name,'id':gid,'error':str(e)})
                    if index + 1 < len(targets):await asyncio.sleep(random.randint(1,3))
            finally:bcast.update(running=False,done=True,current='')
        job = asyncio.create_task(run_broadcast())
        jobs.add(job)
        job.add_done_callback(jobs.discard)

    def broadcast_status():
        return {**bcast,'errors':list(bcast['errors'])}

    async def panel_join(target):
        result = (await join_link(str(target).strip(),ST['ok'])).strip()
        if 'عضو' in result:
            try:await scan_groups()
            except Exception as e:print('خطا در فعال‌سازی بعد از عضویت از پنل:',e)
        return result

    async def panel_leave(target):
        target = str(target).strip().replace('/joingroup/','/joinchat/')
        group_name = ''
        if target.lstrip('-').isdigit():chat_id = int(target)
        else:
            name,is_invite = sputils.parse_username(target)
            if not name:raise ValueError('گروه پیدا نشد.')
            if is_invite:
                chat_id = None
                try:
                    checked = await client(functions.messages.CheckChatInviteRequest(name))
                    chat = getattr(checked,'chat',None)
                    if chat is not None:
                        chat_id = sputils.get_peer_id(chat)
                        group_name = getattr(chat,'title','') or getattr(checked,'title','')
                        if type(checked).__name__ != 'ChatInviteAlready':
                            return f'ربات در این گروه نیست: {group_name or chat_id}'
                except Exception:
                    chat_id = None
                if chat_id is None:
                    try:
                        imported = await client(functions.messages.ImportChatInviteRequest(name))
                        chats = getattr(imported,'chats',[]) or []
                        if chats:
                            chat_id = sputils.get_peer_id(chats[0])
                            group_name = getattr(chats[0],'title','')
                    except errors.UserAlreadyParticipantError:
                        checked = await client(functions.messages.CheckChatInviteRequest(name))
                        chat = getattr(checked,'chat',None)
                        if chat is None:raise ValueError('گروهی از این لینک پیدا نشد.')
                        chat_id = sputils.get_peer_id(chat)
                        group_name = getattr(chat,'title','') or getattr(checked,'title','')
                if chat_id is None:raise ValueError('گروهی از این لینک پیدا نشد.')
            else:
                resolved = await client(functions.contacts.ResolveUsernameRequest(name))
                if not resolved or not resolved.chats:raise ValueError('گروه پیدا نشد.')
                chat_id = sputils.get_peer_id(resolved.chats[0])
                group_name = getattr(resolved.chats[0],'title','')
        group_name = GROUPS.get(str(chat_id),{}).get('name','') or group_name
        inp = await client.get_input_entity(chat_id)
        if isinstance(inp,types.InputPeerChannel):
            await client(functions.channels.LeaveChannelRequest(types.InputChannel(inp.channel_id,inp.access_hash)))
        else:
            await client.kick_participant(chat_id,'me')
        if str(chat_id) in GROUPS:
            GROUPS[str(chat_id)].update(state=False,left=True)
            db.groups.flush()
        return f'ربات از گروه «{group_name or chat_id}» خارج شد.'

    def group_detail(gid):
        GROUP = GROUPS[gid]
        if is_premium(GROUP):
            changed = False
            if not GROUP.get('panel_token'):
                GROUP['panel_token'] = secrets.token_urlsafe(9)
                changed = True
            if not GROUP.get('panel_user'):
                GROUP['panel_user'] = ('group' + str(abs(int(gid)))) if str(gid).lstrip('-').isdigit() else ('group-' + secrets.token_urlsafe(4))
                changed = True
            if not GROUP.get('panel_pass'):
                GROUP['panel_pass'] = secrets.token_urlsafe(12)
                changed = True
            if changed:db.groups.flush()
        daily,weekly,monthly = get_group_period_stats(GROUP)
        now = jdatetime.datetime.now()
        today_key = f"{now.year}-{now.month}-{now.day}"
        try:date_text = jdatetime.datetime.fromtimestamp(int(GROUP.get('date') or 0)).strftime('%Y/%m/%d %H:%M')
        except Exception:date_text = '-'
        return {
            'id':gid,'name':GROUP.get('name',''),'active':GROUP.get('state',False),'left':GROUP.get('left',False),
            'premium':is_premium(GROUP),'plan':plan_text(GROUP),'messages':GROUP.get('messages',0),'date':date_text,
            'owner':GROUP.get('owner'),'admins':len(GROUP.get('admins',{})),'full_admins':len(GROUP.get('full_admins',{})),
            'users':len(USERS.get(gid,{})),'daily':daily,'weekly':weekly,'monthly':monthly,
            'bot_daily':(GROUP.get('bot_daily') or {}).get(today_key,0),'bot_recent':len(Stms.get(gid,[])),
            'silent':len(GROUP.get('silent_list',{})),'black':len(GROUP.get('black_list',{})),'exempt':len(GROUP.get('exempt_list',{})),
            'filters':len(GROUP.get('filterlist',[])),'channels':len(GROUP.get('channels',{})),'timers':len(GROUP.get('AUTOS',[])),
            'rols':GROUP.get('rols',''),'baner':GROUP.get('baner',''),'baner_photo':bool(GROUP.get('baner_photo')),
            'settings':[(name,idx,str(GROUP.get('setting',''))[idx:idx+1] == '1') for name,idx in sorted(Listset.items(),key=lambda kv:kv[1])],
            'panel_user':GROUP.get('panel_user') if is_premium(GROUP) else None,
            'panel_pass':GROUP.get('panel_pass') if is_premium(GROUP) else None,
            'panel_token':GROUP.get('panel_token') if is_premium(GROUP) else None,
            'custom_words':GROUP.get('custom_words') or {},
        }

    async def check_group_login(gid,username,password):
        GROUP = GROUPS.get(gid)
        if not GROUP or not is_premium(GROUP):return False
        user,pw = GROUP.get('panel_user') or '',GROUP.get('panel_pass') or ''
        return bool(user and pw and secrets.compare_digest(str(username),user) and secrets.compare_digest(str(password),pw))

    def group_by_token(token):
        if not token:return None
        for gid,GROUP in GROUPS.items():
            if GROUP.get('panel_token') and GROUP['panel_token'] == token:return gid
        return None

    async def save_group_texts(gid,rols,baner):
        GROUP = GROUPS[gid]
        GROUP['rols'] = rols
        GROUP['baner'] = baner
        db.groups.flush()
        return 'قوانین و بنر گروه ذخیره شد.'

    async def save_group_settings(gid,enabled_indices):
        GROUP = GROUPS[gid]
        setting = list(str(GROUP.get('setting','')))
        enabled = {int(i) for i in enabled_indices}
        for idx in Listset.values():
            if idx < len(setting):setting[idx] = '1' if idx in enabled else '0'
        GROUP['setting'] = ''.join(setting)
        db.groups.flush()
        return 'تنظیمات گروه ذخیره شد.'

    async def clear_banner_photo(gid):
        GROUP = GROUPS[gid]
        if 'baner_photo' in GROUP:del GROUP['baner_photo']
        if 'baner_msg' in GROUP:del GROUP['baner_msg']
        db.groups.flush()
        return 'عکس بنر گروه حذف شد.'

    async def banner_photo_bytes(gid):
        data = GROUPS[gid].get('baner_photo') if gid in GROUPS else None
        if not data:return None
        photo = types.Photo(id=data['id'],access_hash=data['access_hash'],file_reference=base64.b64decode(data.get('file_reference','')),date=None,sizes=[],dc_id=data.get('dc_id',1))
        return await client.download_media(photo,bytes)

    async def save_group_custom(gid,word,answers,old_word=None):
        GROUP = GROUPS[gid]
        word = str(word).replace('آ','ا').strip()
        clean = [str(a).strip() for a in answers if str(a).strip()]
        if not word:raise ValueError('کلمه را وارد کنید.')
        if not clean:raise ValueError('حداقل یک جواب بنویسید.')
        if word in global_words():raise ValueError('این کلمه در سخنگوی عمومی تعریف شده است و برای گروه قابل تغییر نیست.')
        words = GROUP.get('custom_words') or {}
        old_word = str(old_word).replace('آ','ا').strip() if old_word else ''
        if old_word and old_word != word and old_word in words:del words[old_word]
        words[word] = clean
        GROUP['custom_words'] = words
        db.groups.flush()
        return f'کلمه «{word}» با {len(clean)} جواب ذخیره شد.'

    async def delete_group_custom(gid,word):
        GROUP = GROUPS[gid]
        word = str(word).replace('آ','ا').strip()
        words = GROUP.get('custom_words') or {}
        if word in words:
            del words[word]
            GROUP['custom_words'] = words
            db.groups.flush()
            return f'کلمه «{word}» حذف شد.'
        return f'کلمه «{word}» در فهرست نبود.'

    async def save_speaker_word(word,answers,old_word=None):
        word = str(word).replace('آ','ا').strip()
        clean = [str(a).strip() for a in answers if str(a).strip()]
        if not word:raise ValueError('کلمه را وارد کنید.')
        if not clean:raise ValueError('حداقل یک جواب بنویسید.')
        words = db.speak.get('global_custom',{})
        if not isinstance(words,dict):words = {}
        old_word = str(old_word).replace('آ','ا').strip() if old_word else ''
        if old_word and old_word != word and old_word in words:del words[old_word]
        words[word] = clean
        db.speak.set('global_custom',words)
        db.speak.flush()
        return f'کلمه سخنگوی عمومی «{word}» با {len(clean)} جواب ذخیره شد.'

    async def delete_speaker_word(word):
        word = str(word).replace('آ','ا').strip()
        words = db.speak.get('global_custom',{})
        if isinstance(words,dict) and word in words:
            del words[word]
            db.speak.set('global_custom',words)
            db.speak.flush()
            return f'کلمه سخنگوی عمومی «{word}» حذف شد.'
        return f'کلمه «{word}» در فهرست نبود.'

    def speaker_words():
        words = db.speak.get('global_custom',{})
        return words if isinstance(words,dict) else {}

    def default_speaker_words():
        return {word:list(answers) for word,answers in defaults.items()}

    def learned_speaker_words():
        raw = db.speak.get('words',{})
        out = {}
        if isinstance(raw,dict):
            for per_speaker in raw.values():
                if not isinstance(per_speaker,dict):continue
                for word,entries in per_speaker.items():
                    answers = []
                    if isinstance(entries,list):
                        for e in entries:
                            ans = e.get('answer','') if isinstance(e,dict) else str(e)
                            if ans:answers.append(ans)
                    if answers:out.setdefault(word,[]).extend(answers)
        return out

    async def panel_block_user(uid):
        uid = str(uid).strip()
        if not uid.isdecimal():raise ValueError('آیدی عددی کاربر را درست وارد کنید.')
        db.blocked.set(uid,True)
        db.blocked.flush()
        return f'کاربر {uid} مسدود شد؛ ربات به پیام‌هایش جواب نمی‌دهد.'

    async def panel_unblock_user(uid):
        uid = str(uid).strip()
        if not uid.isdecimal():raise ValueError('آیدی عددی کاربر را درست وارد کنید.')
        existed = db.blocked.delete(uid)
        db.blocked.flush()
        return f'مسدودی کاربر {uid} برداشته شد.' if existed else f'کاربر {uid} در فهرست مسدود نیست.'

    def blocked_users():
        return sorted(db.blocked._cache.keys())

    api = SimpleNamespace(
        groups=lambda: [{'id':gid,'name':G['name'],'active':G['state'],'premium':is_premium(G),'plan':plan_text(G),'messages':G['messages']} for gid,G in GROUPS.items()],
        stats=lambda: {'گروه‌ها':len(GROUPS),'روشن':sum(1 for g in GROUPS.values() if g['state']),'اشتراک ویژه':sum(1 for g in GROUPS.values() if is_premium(g))},
        subscribe=subscribe,cancel=cancel_subscription,toggle=toggle_group,broadcast=panel_broadcast,broadcast_status=broadcast_status,join=panel_join,leave=panel_leave,
        group_detail=group_detail,block_user=panel_block_user,unblock_user=panel_unblock_user,blocked_users=blocked_users,
        save_group_texts=save_group_texts,save_group_settings=save_group_settings,clear_banner_photo=clear_banner_photo,banner_photo_bytes=banner_photo_bytes,
        group_by_token=group_by_token,check_group_login=check_group_login,
        save_group_custom=save_group_custom,delete_group_custom=delete_group_custom,
        save_speaker_word=save_speaker_word,delete_speaker_word=delete_speaker_word,speaker_words=speaker_words,default_speaker_words=default_speaker_words,learned_speaker_words=learned_speaker_words)
    panel_on = CONFIG.getboolean('panel','enabled',fallback=True)
    panel_host,panel_port = CONFIG.get('panel','host',fallback='127.0.0.1'),CONFIG.getint('panel','port',fallback=8080)
    if panel_on:
        try:
            jobs.add(client.loop.run_until_complete(panel.start(panel_host,panel_port,panel.load_password(CONFIG.get('panel','password',fallback='')),api)))
            print(f'پنل مدیریت: http://{panel_host}:{panel_port} (رمز در config.ini یا panel.txt)')
        except OSError as e:
            panel_on = False
            print('پنل اجرا نشد:',e)
    print('ربات روشن است.')
    client.run_until_disconnected()


