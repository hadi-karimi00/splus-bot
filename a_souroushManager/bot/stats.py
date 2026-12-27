# هندلرهای آمار، داشبورد و لیست‌ها؛ بدنه توابع همان کد قبلی است و فقط از app.py جدا شده‌اند
import os

import jdatetime
from splusthon.tl import types

from .constants import Listset


def make_stats_handlers(ctx):
    client, USERS, CREATOR, CODER = ctx.client, ctx.USERS, ctx.CREATOR, ctx.CODER
    send_message, getname, tx = ctx.send_message, ctx.getname, ctx.tx
    build_mention_entities, utils = ctx.build_mention_entities, ctx.utils
    time_pass = ctx.time_pass

    def getrank(uid,DICS):
        OWNER = DICS['OWNER']
        FULL_ADMINS = DICS['FULL_ADMINS']
        ADMINS = DICS['ADMINS']
        uid = str(uid)
        if uid == str(CODER) or uid == str(CREATOR):return 'سازنده'
        if OWNER is not None and uid == str(OWNER):return 'مالک'
        if uid in FULL_ADMINS:return 'ادمین ویژه'
        if uid in ADMINS:return 'ادمین'
        return 'کاربر عادی'

    def getranknum(uid,DICS):
        OWNER = DICS['OWNER']
        FULL_ADMINS = DICS['FULL_ADMINS']
        ADMINS = DICS['ADMINS']
        uid = str(uid)
        if uid == str(CODER) or uid == str(CREATOR):return 4
        if OWNER is not None and uid == str(OWNER):return 3
        if uid in FULL_ADMINS:return 2
        if uid in ADMINS:return 1
        return 0

    def get_group_period_stats(GROUP):
        now_dt = jdatetime.datetime.fromtimestamp(utils.get_iran_timestamp())
        today_str = f"{now_dt.year}-{now_dt.month}-{now_dt.day}"
        week_num = now_dt.isocalendar()[1]
        week_str = f"{now_dt.year}-W{week_num}"
        month_str = f"{now_dt.year}-{now_dt.month}"
        daily_count = 0
        weekly_count = 0
        monthly_count = 0
        if 'daily' in GROUP and today_str in GROUP['daily']:daily_count = GROUP['daily'][today_str]
        if 'weekly' in GROUP and week_str in GROUP['weekly']:weekly_count = GROUP['weekly'][week_str]
        if 'monthly' in GROUP and month_str in GROUP['monthly']:monthly_count = GROUP['monthly'][month_str]
        return daily_count,weekly_count,monthly_count

    def get_user_period_stats(ckey,sid):
        daily_count = 0
        weekly_count = 0
        monthly_count = 0
        if ckey in USERS and sid in USERS[ckey]:
            udata = USERS[ckey][sid]
            if len(udata) > 4 and isinstance(udata[4],dict):
                now_dt = jdatetime.datetime.fromtimestamp(utils.get_iran_timestamp())
                today_str = f"{now_dt.year}-{now_dt.month}-{now_dt.day}"
                week_num = now_dt.isocalendar()[1]
                week_str = f"{now_dt.year}-W{week_num}"
                month_str = f"{now_dt.year}-{now_dt.month}"
                stats = udata[4]
                if 'daily' in stats and today_str in stats['daily']:daily_count = stats['daily'][today_str]
                if 'weekly' in stats and week_str in stats['weekly']:weekly_count = stats['weekly'][week_str]
                if 'monthly' in stats and month_str in stats['monthly']:monthly_count = stats['monthly'][month_str]
        return daily_count,weekly_count,monthly_count

    async def get_display_name(ckey,uid_s):
        uid_s = str(uid_s)
        if ckey in USERS and uid_s in USERS[ckey]:
            udata = USERS[ckey][uid_s]
            if udata[2] and str(udata[2]) != 'بدون لقب':
                return str(udata[2])
            if len(udata) > 5 and udata[5]:
                return str(udata[5])
        try:
            fn = await getname(client,int(uid_s))
        except:
            fn = 'بدون نام'
        if not fn or not str(fn).strip():fn = 'بدون نام'
        if ckey in USERS and uid_s in USERS[ckey]:
            udata = USERS[ckey][uid_s]
            if len(udata) < 5:udata.append({})
            if len(udata) < 6:udata.append(fn)
            else:udata[5] = fn
        return fn

    async def w_status_me(DICS):
        chat_id = DICS['chat_id']
        message_id = DICS['message_id']
        sender_id = DICS['sender_id']
        ckey = str(chat_id)
        rank = getrank(sender_id,DICS)
        mess = tx(f"مقام 「 {rank} 」",4)
        try:
            user = await client.get_entity(sender_id)
            if user and isinstance(user,types.User):
                fn = user.first_name or ''
                ln = user.last_name or ''
                un = user.username or ''
                if fn:mess += tx(f"اسم : {fn}")
                if ln:mess += tx(f"فامیلی : {ln}")
                if un:mess += tx(f"آیدی : @{un}")
        except:pass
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
        mess += f"\n{sender_id}\n─┅━━━━━━━┅─"
        _nick = USERS[ckey][str(sender_id)][2] if ckey in USERS and str(sender_id) in USERS[ckey] else None
        ents = await build_mention_entities(client,[(_nick,int(sender_id))],mess,0) if _nick else None
        await send_message(DICS,mess,message_id,entities=ents)
        return True

    async def w_dashboard(DICS):
        GROUP = DICS['GROUP']
        message_id = DICS['message_id']
        SETTING_KEYS = DICS['SETTING_KEYS']
        now = jdatetime.datetime.fromtimestamp(utils.get_iran_timestamp())
        nowstr = f"{now.year}-{now.month}-{now.day}"
        mess = tx("داشبورد",4) + tx(f"زمان : {nowstr}")
        for lock in Listset:
            res = ''
            if int(SETTING_KEYS[Listset[lock]]) == 0:res = '「 خاموش 」'
            mess += tx(f"{lock} {res}")
        mess += '\n'
        mess += tx(f"تعداد اخطار : {GROUP['warnning']}")
        await send_message(DICS,mess,message_id)
        return True

    async def w_list_lists(DICS):
        message_id = DICS['message_id']
        mess = tx("لیست ها",4)
        items = ["لیست دستورات","لیست قفل","لیست ویژه","لیست ادمین","لیست سکوت","لیست معاف","لیست فیلتر","لیست کلمات","لیست جوین اجباری","لیست یادداشت","لیست کیل","لیست کلید","لیست متادیتا"]
        items = sorted(items,key=len)
        for text in items:
            mess += tx(text,1)
        await send_message(DICS,mess,message_id)
        return True

    async def w_status_gap(DICS):
        chat_id = DICS['chat_id']
        GROUP = DICS['GROUP']
        message_id = DICS['message_id']
        ckey = str(chat_id)
        mess = tx(f"امار گروه 「 {GROUP['name']} 」",4)
        listMems = []
        allMes = 0
        if ckey in USERS:
            for mems in USERS[ckey]:
                allMes += int(USERS[ckey][mems][0])
                listMems.append({'mes':int(USERS[ckey][mems][0]),'name':str(USERS[ckey][mems][2]),'id':str(mems)})
        now = jdatetime.datetime.fromtimestamp(utils.get_iran_timestamp())
        time_oj = jdatetime.datetime.fromtimestamp(int(GROUP['date']))
        mess += tx(f"شروع فعالیت : {str(time_oj)}")
        mess += tx(f"زمان : {str(now)}\n")
        mess += tx(f"تعداد کل پیام ثبت شده : {GROUP['messages']}")
        mess += tx(f"تعداد کل پیام مجاز : {allMes}")
        daily_count,weekly_count,monthly_count = get_group_period_stats(GROUP)
        mess += tx(f"پیام امروز : {daily_count}")
        mess += tx(f"پیام این هفته : {weekly_count}")
        mess += tx(f"پیام این ماه : {monthly_count}")
        mess += tx(f"تعداد جوین شده : {GROUP['actions']['join']}")
        mess += tx(f"تعداد افزوده شده : {GROUP['actions']['add']}")
        mess += tx(f"تعداد لفت داده : {GROUP['actions']['left']}")
        mess += tx(f"تعداد بن شده : {GROUP['actions']['bans']}")
        mess += '\n'
        mess += 'به ترتیب تعداد پیام ها  ━━━━━━━━┅─\n\n'
        listMems.sort(reverse=True,key=lambda e:e['mes'])
        limit = 1
        cups = {1:'♔',2:'♕',3:'♖'}
        mention_list = []
        base_offset = len(mess)
        for member in listMems:
            if limit > 20:break
            rank = getrank(member['id'],DICS)
            countms = member['mes']
            nickname = await get_display_name(ckey,member['id'])
            if rank and len(rank) > 0:rank = f" - {rank}"
            if limit in cups:
                mess += f"{limit}.کاربر {nickname} با {countms}{rank} - {cups[limit]}\n"
            else:
                mess += f"{limit}.کاربر {nickname} با {countms}{rank}\n"
            mention_list.append((nickname,int(member['id'])))
            limit += 1
        ents = await build_mention_entities(client,mention_list,mess,base_offset) if mention_list else None
        await send_message(DICS,mess,message_id,entities=ents)
        return True

    async def w_status_users(DICS):
        chat_id = DICS['chat_id']
        GROUP = DICS['GROUP']
        message_id = DICS['message_id']
        ckey = str(chat_id)
        mess = tx(f"امار اعضا 「 {GROUP['name']} 」",4)
        listMems = []
        allMes = 0
        if ckey in USERS:
            for mems in USERS[ckey]:
                allMes += int(USERS[ckey][mems][0])
                listMems.append({'mes':int(USERS[ckey][mems][0]),'name':str(USERS[ckey][mems][2]),'id':str(mems)})
        mess += tx(f"تعداد کل پیام ثبت شده : {GROUP['messages']}")
        mess += tx(f"تعداد کل پیام مجاز : {allMes}")
        daily_count,weekly_count,monthly_count = get_group_period_stats(GROUP)
        mess += tx(f"پیام امروز : {daily_count}")
        mess += tx(f"پیام این هفته : {weekly_count}")
        mess += tx(f"پیام این ماه : {monthly_count}\n")
        mess += 'به ترتیب تعداد پیام ها  ━━━━━━━━┅─\n\n'
        listMems.sort(reverse=True,key=lambda e:e['mes'])
        limit = 1
        cups = {1:'♔',2:'♕',3:'♖'}
        mention_list = []
        base_offset = len(mess)
        for member in listMems:
            if limit > 100:break
            rank = getrank(member['id'],DICS)
            countms = member['mes']
            nickname = await get_display_name(ckey,member['id'])
            if rank and len(rank) > 0:rank = f" - {rank}"
            if limit in cups:
                mess += f"{limit}.کاربر {nickname} با {countms}{rank} - {cups[limit]}\n"
            else:
                mess += f"{limit}.کاربر {nickname} با {countms}{rank}\n"
            mention_list.append((nickname,int(member['id'])))
            limit += 1
        ents = await build_mention_entities(client,mention_list,mess,base_offset) if mention_list else None
        await send_message(DICS,mess,message_id,entities=ents)
        return True

    async def w_status_all(DICS):
        chat_id = DICS['chat_id']
        GROUP = DICS['GROUP']
        message_id = DICS['message_id']
        ckey = str(chat_id)
        mess = tx(f"امار کل 「 {GROUP['name']} 」",4)
        listMems = []
        allMes = 0
        if ckey in USERS:
            for mems in USERS[ckey]:
                allMes += int(USERS[ckey][mems][0])
                listMems.append({'mes':int(USERS[ckey][mems][0]),'name':str(USERS[ckey][mems][2]),'id':str(mems)})
        mess += tx(f"تعداد کل پیام ثبت شده : {GROUP['messages']}")
        mess += tx(f"تعداد کل پیام مجاز : {allMes}")
        daily_count,weekly_count,monthly_count = get_group_period_stats(GROUP)
        mess += tx(f"پیام امروز : {daily_count}")
        mess += tx(f"پیام این هفته : {weekly_count}")
        mess += tx(f"پیام این ماه : {monthly_count}")
        listMems.sort(reverse=True,key=lambda e:e['mes'])
        count_full_admins = 0
        count_admins = 0
        count_members = 0
        limit = 1
        count_all = len(listMems)
        manage_list = ''
        for member in listMems:
            ranknum = getranknum(member['id'],DICS)
            if ranknum == 4:rank = 'سازنده'
            elif ranknum == 3:rank = 'مالک'
            elif ranknum == 2:
                rank = 'ادمین ویژه'
                count_full_admins += 1
            elif ranknum == 1:
                rank = 'ادمین'
                count_admins += 1
            else:rank = ''
            count_members += 1
            countms = member['mes']
            nickname = await get_display_name(ckey,member['id'])
            if rank and len(rank) > 0:rank = f" - {rank}"
            manage_list += f"{limit}.کاربر {nickname} با {countms}{rank}\n"
            limit += 1
        mess += tx(f"تعداد کاربران ویژه : {count_full_admins}")
        mess += tx(f"تعداد ادمین ها : {count_admins}")
        mess += tx(f"تعداد کاربران : {count_members}")
        mess += tx(f"تعداد کل : {count_all}")
        mess += '\nتعداد پیام ها  ━━━━━━━━┅─\n\n'
        mess += manage_list
        caption = tx(f"تعداد کاربران ویژه : {count_full_admins}")
        caption += tx(f"تعداد ادمین ها : {count_admins}")
        caption += tx(f"تعداد کاربران : {count_members}")
        caption += tx(f"تعداد کل : {count_all}")
        listMembers = f'listMembers_{chat_id}.txt'
        try:
            with open(listMembers,"w",encoding="utf-8") as f:
                f.write(mess)
            await client.send_file(chat_id,listMembers,caption=caption,reply_to=message_id,force_document=False)
        except Exception as e:
            print(f'send_file error: {e}')
            await send_message(DICS,mess,message_id)
        finally:
            if os.path.exists(listMembers):os.remove(listMembers)
        return True

    async def w_reports(DICS):
        GROUP = DICS['GROUP']
        message_id = DICS['message_id']
        mess = tx("امار پیام",4)
        reports = GROUP['type_messages']
        empty = True
        for report in reports:
            empty = False
            mess += tx(f"{report} : {reports[report]}")
        if empty:
            mess += tx("هیچ دیتایی شناسایی نشده است.")
        await send_message(DICS,mess,message_id)
        return True

    async def w_status_group(DICS):
        chat_id = DICS['chat_id']
        GROUP = DICS['GROUP']
        message_id = DICS['message_id']
        ckey = str(chat_id)
        mess = tx(f"وضعیت گروه 「 {GROUP['name']} 」",4)
        listMems = []
        allMes = 0
        if ckey in USERS:
            for mems in USERS[ckey]:
                allMes += int(USERS[ckey][mems][0])
                listMems.append({'mes':int(USERS[ckey][mems][0]),'name':str(USERS[ckey][mems][2]),'id':str(mems)})
        listMems.sort(reverse=True,key=lambda e:e['mes'])
        count_full_admins = 0
        count_admins = 0
        count_members = 0
        for member in listMems:
            ranknum = getranknum(member['id'],DICS)
            if ranknum == 2:count_full_admins += 1
            elif ranknum == 1:count_admins += 1
            count_members += 1
        now = jdatetime.datetime.fromtimestamp(utils.get_iran_timestamp())
        time_oj = jdatetime.datetime.fromtimestamp(int(GROUP['date']))
        time_pass_activity = utils.get_iran_timestamp() - int(GROUP['date'])
        mess += tx(f"شروع فعالیت : {str(time_oj)}")
        mess += tx(f"زمان : {str(now)}")
        if GROUP['timeout']:
            remaining = GROUP['timeout'] - utils.get_iran_timestamp()
            if remaining > 0:
                mess += tx(f"{time_pass(remaining)} از شارژ گروه باقی مانده است.")
            else:
                mess += tx("شارژ گروه تمام شده است.")
        else:
            mess += tx("برای گروه شارژی تایین نشده است.")
        mess += tx(f"مدت زمان فعالیت : {time_pass(time_pass_activity)}")
        mess += '\n'
        mess += tx(f"تعداد کل پیام ثبت شده : {GROUP['messages']}")
        mess += tx(f"تعداد کل پیام مجاز : {allMes}")
        daily_count,weekly_count,monthly_count = get_group_period_stats(GROUP)
        mess += tx(f"پیام امروز : {daily_count}")
        mess += tx(f"پیام این هفته : {weekly_count}")
        mess += tx(f"پیام این ماه : {monthly_count}")
        mess += tx(f"تعداد جوین شده : {GROUP['actions']['join']}")
        mess += tx(f"تعداد افزوده شده : {GROUP['actions']['add']}")
        mess += tx(f"تعداد لفت داده : {GROUP['actions']['left']}")
        mess += tx(f"تعداد بن شده : {GROUP['actions']['bans']}")
        mess += '\n'
        mess += tx(f"تعداد کاربران ویژه : {count_full_admins}")
        mess += tx(f"تعداد ادمین ها : {count_admins}")
        mess += tx(f"تعداد کاربران فعال : {count_members}")
        mess += "\n"
        mess += 'برترین افراد ━━━━━━━━┅─\n\n'
        limit = 1
        cups = {1:'♔',2:'♕',3:'♖'}
        mention_list = []
        base_offset = len(mess)
        for member in listMems:
            if limit > 3:break
            rank = getrank(member['id'],DICS)
            countms = member['mes']
            nickname = await get_display_name(ckey,member['id'])
            if rank and len(rank) > 0:rank = f" - {rank}"
            if limit in cups:
                line = f"{limit}.کاربر {nickname} با {countms}{rank} - {cups[limit]}\n"
                mess += line
                mention_list.append((nickname,int(member['id'])))
            else:
                mess += f"{limit}.کاربر {nickname} با {countms}{rank}\n"
            limit += 1
        ents = await build_mention_entities(client,mention_list,mess,base_offset) if mention_list else None
        await send_message(DICS,mess,message_id,entities=ents)
        return True


    return {'getrank':getrank, 'getranknum':getranknum, 'get_group_period_stats':get_group_period_stats, 'get_user_period_stats':get_user_period_stats, 'get_display_name':get_display_name, 'w_status_me':w_status_me, 'w_dashboard':w_dashboard, 'w_list_lists':w_list_lists, 'w_status_gap':w_status_gap, 'w_status_users':w_status_users, 'w_status_all':w_status_all, 'w_reports':w_reports, 'w_status_group':w_status_group}
