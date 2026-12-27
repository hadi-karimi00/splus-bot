# هندلرهای مدیریت کاربر و گروه؛ بدنه توابع همان کد قبلی است و فقط از app.py جدا شده‌اند
from .community import log
import base64
import json


def make_moderation_handlers(ctx):
    client, USERS = ctx.client, ctx.USERS
    send_message, getname, tx = ctx.send_message, ctx.getname, ctx.tx
    build_mention_entities, ban_member = ctx.build_mention_entities, ctx.ban_member
    set_rights, is_protected = ctx.set_rights, ctx.is_protected
    reset_user = ctx.reset_user
    charge_group, leave_group = ctx.charge_group, ctx.leave_group
    BOTID, CREATOR, CODER, types = ctx.BOTID, ctx.CREATOR, ctx.CODER, ctx.types
    get_user_period_stats = ctx.get_user_period_stats

    async def promote_fulladmin(client,targetuids,chat_id,DICS,okicon,message_id,OWNER,FULL_ADMINS,GROUP):
        if not isinstance(targetuids,list):targetuids = [targetuids]
        done,skip = [],[]
        note = ''
        for tuid in targetuids:
            fn = await getname(client,tuid)
            if tuid in (CREATOR,OWNER,CODER,BOTID) or str(tuid) in FULL_ADMINS:
                skip.append((fn,tuid))
                continue
            note = await set_rights(chat_id,tuid,is_admin=True,add_admins=False,manage_call=True,ban_users=True,delete_messages=True,invite_users=True,pin_messages=True,change_info=False)
            if note:
                await send_message(DICS,f'ارتقای {tuid} انجام نشد. مجوز افزودن مدیر در سروش را بررسی کنید.',message_id)
                note=''
                continue
            GROUP['admins'].pop(str(tuid),None)
            GROUP['full_admins'][str(tuid)] = fn
            log(GROUP,DICS['sender_id'],f'مدیر ویژه {tuid}')
            done.append((fn,tuid))
        if done:
            names = [f'「 {fn} 」' for fn,_ in done]
            text = tx(f"کاربر {' و '.join(names)} ادمین ویژه شد. {okicon}{note}",2)
            ents = await build_mention_entities(client,done,text,2)
            await send_message(DICS,text,message_id,entities=ents)
        if skip:
            names = [f'「 {fn} 」' for fn,_ in skip]
            text = tx(f"کاربر {' و '.join(names)} از قبل ویژه بود. {okicon}",2)
            ents = await build_mention_entities(client,skip,text,2)
            await send_message(DICS,text,message_id,entities=ents)
        return True

    async def promote_owner(client,targetuid,chat_id,DICS,okicon,message_id,OWNER,GROUP):
        fn = await getname(client,targetuid)
        if targetuid == BOTID:
            await send_message(DICS,'ربات نمی‌تواند مالک باشد.',message_id)
            return True
        if targetuid == CREATOR:
            await send_message(DICS,tx(f"شما سازنده من هستید. {okicon}",2),message_id)
            return True
        if targetuid == CODER:
            await send_message(DICS,tx(f"کاربر 「 {fn} 」 ایشون کدر من هست. {okicon}",2),message_id)
            return True
        if targetuid == OWNER:
            await send_message(DICS,tx(f"کاربر 「 {fn} 」 ایشون از قبل مالک هست. {okicon}",2),message_id)
            return True
        note = await set_rights(chat_id,targetuid,is_admin=True,add_admins=True,manage_call=True,ban_users=True,delete_messages=True,invite_users=True,pin_messages=True,change_info=True)
        if note:
            await send_message(DICS,'مالک تغییر نکرد. دسترسی ربات را بررسی کنید.',message_id)
            return True
        GROUP['admins'].pop(str(targetuid),None)
        GROUP['full_admins'].pop(str(targetuid),None)
        GROUP['owner'] = targetuid
        log(GROUP,DICS['sender_id'],f'مالک {targetuid}')
        text = tx(f"کاربر 「 {fn} 」 مالک شد. {okicon}{note}",2)
        ents = await build_mention_entities(client,[(fn,targetuid)],text,2)
        await send_message(DICS,text,message_id,entities=ents)
        return True

    async def demote_admin(client,targetuids,chat_id,DICS,okicon,message_id,OWNER,FULL_ADMINS,ADMINS,GROUP):
        if not isinstance(targetuids,list):targetuids = [targetuids]
        done,skip = [],[]
        note = ''
        for tuid in targetuids:
            fn = await getname(client,tuid)
            if tuid in (CREATOR,CODER,BOTID) or (tuid==OWNER and DICS['sender_id'] not in (CREATOR,CODER)):
                skip.append((fn,tuid));continue
            tus = str(tuid)
            if tus not in FULL_ADMINS and tus not in ADMINS and tuid != OWNER:
                skip.append((fn,tuid));continue
            failure = await set_rights(chat_id,tuid,is_admin=False)
            if failure:note=' نقش داخلی لغو شد. دسترسی سروش بعضی اعضا را جداگانه بررسی کنید.'
            log(GROUP,DICS['sender_id'],f'برکناری {tuid}')
            if tuid == OWNER:GROUP['owner'] = CREATOR
            if tus in GROUP['full_admins']:GROUP['full_admins'].pop(tus)
            if tus in GROUP['admins']:GROUP['admins'].pop(tus)
            done.append((fn,tuid))
        if done:
            names = [f'「 {fn} 」' for fn,_ in done]
            text = tx(f"کاربر {' و '.join(names)} برکنار شد. {okicon}{note}",2)
            ents = await build_mention_entities(client,done,text,2)
            await send_message(DICS,text,message_id,entities=ents)
        if skip:
            names = [f'「 {fn} 」' for fn,_ in skip]
            text = tx(f"کاربر {' و '.join(names)} قابل برکناری نیست. {okicon}",2)
            ents = await build_mention_entities(client,skip,text,2)
            await send_message(DICS,text,message_id,entities=ents)
        return True
    
    async def w_leave_group(DICS):
        await leave_group(client,DICS['chat_id'],DICS,DICS['okicon'],DICS['message_id'])
        return False

    async def w_delete_charge(DICS):
        await charge_group(client,'حذف',DICS['chat_id'],DICS,DICS['okicon'],DICS['message_id'],DICS['GROUP'])
        return True

    async def w_promote_fulladmin(DICS,tuid):
        await promote_fulladmin(client,[tuid],DICS['chat_id'],DICS,DICS['okicon'],DICS['message_id'],DICS['OWNER'],DICS['FULL_ADMINS'],DICS['GROUP'])
        return True

    async def w_promote_owner(DICS,tuid):
        await promote_owner(client,tuid,DICS['chat_id'],DICS,DICS['okicon'],DICS['message_id'],DICS['OWNER'],DICS['GROUP'])
        return True

    async def w_demote_admin(DICS,tuid):
        await demote_admin(client,[tuid],DICS['chat_id'],DICS,DICS['okicon'],DICS['message_id'],DICS['OWNER'],DICS['FULL_ADMINS'],DICS['ADMINS'],DICS['GROUP'])
        return True

    async def w_clear_fulladmins(DICS):
        chat_id = DICS['chat_id']
        GROUP = DICS['GROUP']
        okicon = DICS['okicon']
        message_id = DICS['message_id']
        full_admins = GROUP['full_admins']
        if not full_admins:
            await send_message(DICS,tx(f"لیست ویژه خالی است. {okicon}",2),message_id)
            return True
        count = 0
        for uid in list(full_admins.keys()):
            await set_rights(chat_id,int(uid),is_admin=False)
            full_admins.pop(uid)
            count += 1
        await send_message(DICS,tx(f"لیست ویژه پاکسازی شد. 「 {count} نفر 」 {okicon}",2),message_id)
        return True

    async def w_clear_blacklist(DICS):
        chat_id = DICS['chat_id']
        GROUP = DICS['GROUP']
        okicon = DICS['okicon']
        message_id = DICS['message_id']
        black_list = GROUP['black_list']
        if not black_list:
            await send_message(DICS,tx(f"لیست سیاه خالی است. {okicon}",2),message_id)
            return True
        count = 0
        for uid in list(black_list.keys()):
            try:
                await client.edit_permissions(chat_id,int(uid),view_messages=True,send_messages=True,send_media=True,send_stickers=True,send_gifs=True,send_games=True,send_inline=True,embed_link_previews=True,send_polls=True,change_info=True,invite_users=True,pin_messages=True)
            except:pass
            black_list.pop(uid)
            count += 1
        await send_message(DICS,tx(f"لیست سیاه پاکسازی شد. 「 {count} نفر 」 {okicon}",2),message_id)
        return True

    async def w_clear_all_warnings(DICS):
        chat_id = DICS['chat_id']
        okicon = DICS['okicon']
        message_id = DICS['message_id']
        ckey = str(chat_id)
        count = 0
        if ckey in USERS:
            for uid in USERS[ckey]:
                if USERS[ckey][uid][1] > 0:
                    USERS[ckey][uid][1] = 0
                    count += 1
        await send_message(DICS,tx(f"تمام اخطارهای کاربران با موفقیت حذف شد. 「 {count} نفر 」 {okicon}",2),message_id)
        return True

    async def w_show_charge(DICS):
        await charge_group(client,'نمایش',DICS['chat_id'],DICS,DICS['okicon'],DICS['message_id'],DICS['GROUP'])
        return True

    async def w_ban_reply(DICS,tuid):
        chat_id = DICS['chat_id']
        GROUP = DICS['GROUP']
        okicon = DICS['okicon']
        message_id = DICS['message_id']
        fn = await getname(client,tuid)
        if await is_protected(DICS,tuid,fn):return True
        if await ban_member(chat_id,tuid):
            reset_user(tuid,chat_id)
            GROUP['actions']['bans'] += 1
            log(GROUP,DICS['sender_id'],f'بن {tuid}')
            text = tx(f"کاربر 「 {fn} 」 با موفقیت بن شد. {okicon}",2)
        else:text = tx(f"کاربر 「 {fn} 」 بن نشد؛ ربات باید ادمین با دسترسی بن باشد. {okicon}",2)
        ents = await build_mention_entities(client,[(fn,tuid)],text,2)
        await send_message(DICS,text,message_id,entities=ents)
        return True

    async def w_pin_reply(DICS,tuid):
        chat_id = DICS['chat_id']
        okicon = DICS['okicon']
        message_id = DICS['message_id']
        reply_id = DICS.get('is_reply',None)
        if not reply_id:
            await send_message(DICS,tx(f"روی پیام مورد نظر ریپلای کنید. {okicon}",2),message_id)
            return True
        try:
            await client.pin_message(chat_id,reply_id)
            await send_message(DICS,tx(f"پیام با موفقیت پین شد. {okicon}",2),message_id)
        except:
            await send_message(DICS,tx(f"پین کردن پیام ناموفق بود. {okicon}",2),message_id)
        return True

    async def w_promote_admin_reply(DICS,tuid):
        chat_id = DICS['chat_id']
        GROUP = DICS['GROUP']
        okicon = DICS['okicon']
        message_id = DICS['message_id']
        fn = await getname(client,tuid)
        if await is_protected(DICS,tuid,fn):return True
        note = await set_rights(chat_id,tuid,is_admin=True,add_admins=False,manage_call=False,ban_users=True,delete_messages=True,invite_users=True,pin_messages=True,change_info=False)
        if note:
            await send_message(DICS,'ارتقا انجام نشد. مجوز افزودن مدیر را بررسی کنید.',message_id)
            return True
        GROUP['admins'][str(tuid)] = fn
        log(GROUP,DICS['sender_id'],f'مدیر عادی {tuid}')
        text = tx(f"کاربر 「 {fn} 」 ادمین شد. {okicon}{note}",2)
        ents = await build_mention_entities(client,[(fn,tuid)],text,2)
        await send_message(DICS,text,message_id,entities=ents)
        return True

    async def w_demote_admin_reply(DICS,tuid):
        chat_id = DICS['chat_id']
        GROUP = DICS['GROUP']
        okicon = DICS['okicon']
        message_id = DICS['message_id']
        ADMINS = DICS['ADMINS']
        fn = await getname(client,tuid)
        if await is_protected(DICS,tuid,fn,admins=False):return True
        if str(tuid) not in ADMINS:
            await send_message(DICS,tx(f"کاربر 「 {fn} 」 ایشون ادمین نیست. {okicon}",2),message_id)
            return True
        note = await set_rights(chat_id,tuid,is_admin=False)
        if str(tuid) in GROUP['admins']:GROUP['admins'].pop(str(tuid))
        text = tx(f"کاربر 「 {fn} 」 برکنار شد. {okicon}{note}",2)
        ents = await build_mention_entities(client,[(fn,tuid)],text,2)
        await send_message(DICS,text,message_id,entities=ents)
        return True

    async def w_silent_reply(DICS,tuid):
        chat_id = DICS['chat_id']
        GROUP = DICS['GROUP']
        okicon = DICS['okicon']
        message_id = DICS['message_id']
        fn = await getname(client,tuid)
        if await is_protected(DICS,tuid,fn):return True
        ckey = str(chat_id)
        tus = str(tuid)
        if ckey not in USERS:USERS[ckey] = {}
        if tus not in USERS[ckey]:USERS[ckey][tus] = [0,0,'بدون لقب','ناشناس']
        if tus in GROUP['silent_list']:
            text = tx(f"کاربر 「 {fn} 」 در لیست سکوت بود. {okicon}",2)
            ents = await build_mention_entities(client,[(fn,tuid)],text,2)
            await send_message(DICS,text,message_id,entities=ents)
        else:
            GROUP['silent_list'][tus] = fn
            log(GROUP,DICS['sender_id'],f'سکوت {tuid}')
            text = tx(f"کاربر 「 {fn} 」 با موفقیت به لیست سکوت اضافه شد. {okicon}",2)
            ents = await build_mention_entities(client,[(fn,tuid)],text,2)
            await send_message(DICS,text,message_id,entities=ents)
        return True

    async def w_exempt_reply(DICS,tuid):
        GROUP = DICS['GROUP']
        okicon = DICS['okicon']
        message_id = DICS['message_id']
        fn = await getname(client,tuid)
        if await is_protected(DICS,tuid,fn,admins=False):return True
        tus = str(tuid)
        if tus in GROUP['exempt_list']:
            text = tx(f"کاربر 「 {fn} 」 در لیست معاف بود. {okicon}",2)
        else:
            GROUP['exempt_list'][tus] = fn
            text = tx(f"کاربر 「 {fn} 」 با موفقیت به لیست معاف اضافه شد. {okicon}",2)
        ents = await build_mention_entities(client,[(fn,tuid)],text,2)
        await send_message(DICS,text,message_id,entities=ents)
        return True

    async def w_kill_reply(DICS,tuid):
        chat_id = DICS['chat_id']
        GROUP = DICS['GROUP']
        okicon = DICS['okicon']
        message_id = DICS['message_id']
        fn = await getname(client,tuid)
        if await is_protected(DICS,tuid,fn):return True
        ckey = str(chat_id)
        tus = str(tuid)
        if ckey not in USERS:USERS[ckey] = {}
        if tus not in USERS[ckey]:USERS[ckey][tus] = [0,0,'بدون لقب','ناشناس']
        if tus in GROUP['black_list']:
            text = tx(f"کاربر 「 {fn} 」 در لیست کیل بود. {okicon}",2)
            ents = await build_mention_entities(client,[(fn,tuid)],text,2)
            await send_message(DICS,text,message_id,entities=ents)
        else:
            GROUP['black_list'][tus] = [fn,1]
            text = tx(f"کاربر 「 {fn} 」 با موفقیت به لیست کیل اضافه شد. {okicon}",2)
            ents = await build_mention_entities(client,[(fn,tuid)],text,2)
            await send_message(DICS,text,message_id,entities=ents)
        return True

    async def w_warning_reply(DICS,tuid):
        chat_id = DICS['chat_id']
        GROUP = DICS['GROUP']
        okicon = DICS['okicon']
        message_id = DICS['message_id']
        ADMINS = DICS['ADMINS']
        fn = await getname(client,tuid)
        if await is_protected(DICS,tuid,fn,admins=False):return True
        ckey = str(chat_id)
        tus = str(tuid)
        if ckey not in USERS:USERS[ckey] = {}
        if tus not in USERS[ckey]:USERS[ckey][tus] = [0,0,'بدون لقب','ناشناس']
        isadmin = str(tuid) in ADMINS
        max_warn = GROUP['warnning']
        log(GROUP,DICS['sender_id'],f'اخطار {tuid}')
        pscount = USERS[ckey][tus][1] + 1
        if pscount >= max_warn:
            if isadmin:
                GROUP['admins'].pop(str(tuid))
                reset_user(tuid,chat_id)
                note = await set_rights(chat_id,tuid,is_admin=False)
                text = tx(f"کاربر 「 {fn} 」「{pscount}/{max_warn}」⟁ ادمین برکنار شد. {okicon}{note}",2)
            else:
                USERS[ckey][tus][1] = pscount
                if await ban_member(chat_id,tuid):
                    reset_user(tuid,chat_id)
                    GROUP['actions']['bans'] += 1
                    text = tx(f"کاربر 「 {fn} 」「{pscount}/{max_warn}」⦻ با موفقیت بن شد. {okicon}",2)
                else:text = tx(f"کاربر 「 {fn} 」「{pscount}/{max_warn}」⟁ بن نشد؛ ربات باید ادمین با دسترسی بن باشد. {okicon}",2)
        else:
            USERS[ckey][tus][1] = pscount
            text = tx(f"کاربر 「 {fn} 」「{pscount}/{max_warn}」⟁ {okicon}",2)
        ents = await build_mention_entities(client,[(fn,tuid)],text,2)
        await send_message(DICS,text,message_id,entities=ents)
        return True

    async def w_status_reply(DICS,tuid):
        chat_id = DICS['chat_id']
        message_id = DICS['message_id']
        OWNER = DICS['OWNER']
        FULL_ADMINS = DICS['FULL_ADMINS']
        ADMINS = DICS['ADMINS']
        if tuid == CREATOR or tuid == CODER:rank = 'سازنده ⚡'
        elif tuid == OWNER:rank = 'مالک ♛'
        elif str(tuid) in FULL_ADMINS:rank = 'ادمین ویژه ★'
        elif str(tuid) in ADMINS:rank = 'ادمین ☆'
        else:rank = 'کاربر عادی ○'
        mess = tx(f"مقام 「 {rank} 」",4)
        try:
            ent = await client.get_entity(tuid)
            if ent and isinstance(ent,types.User):
                if ent.first_name:mess += tx(f"اسم : {ent.first_name}",1)
                if ent.last_name:mess += tx(f"فامیلی : {ent.last_name}",1)
                if ent.username:mess += tx(f"آیدی : @{ent.username}",1)
        except:pass
        ckey = str(chat_id)
        tus = str(tuid)
        if ckey in USERS and tus in USERS[ckey]:
            ud = USERS[ckey][tus]
            mess += tx(f"لقب : {ud[2]}",1)
            mess += tx(f"اصل : {ud[3]}",1)
            mess += tx(f"تعداد پیام : {ud[0]}",1)
            mess += tx(f"تعداد اخطار : {ud[1]}",1)
            daily_count,weekly_count,monthly_count = get_user_period_stats(ckey,tus)
            mess += tx(f"پیام امروز : {daily_count}",1)
            mess += tx(f"پیام این هفته : {weekly_count}",1)
            mess += tx(f"پیام این ماه : {monthly_count}",1)
        mess += f"\n{tx(str(tuid))}\n─┅━━━━━━━┅─"
        await send_message(DICS,mess,message_id)
        return True

    async def w_unban_reply(DICS,tuid):
        chat_id = DICS['chat_id']
        okicon = DICS['okicon']
        message_id = DICS['message_id']
        try:
            await client.edit_permissions(chat_id,tuid,view_messages=True,send_messages=True,send_media=True,send_stickers=True,send_gifs=True,send_games=True,send_inline=True,embed_link_previews=True,send_polls=True,change_info=True,invite_users=True,pin_messages=True)
            reset_user(tuid,chat_id)
            log(DICS["GROUP"],DICS["sender_id"],f"رفع محدودیت {tuid}")
        except:
            await send_message(DICS,tx(f"رفع محدودیت نشد. {okicon}",2),message_id)
            return True
        fn = await getname(client,tuid)
        text = tx(f"کاربر 「 {fn} 」 رفع محدودیت شد. {okicon}",2)
        ents = await build_mention_entities(client,[(fn,tuid)],text,2)
        await send_message(DICS,text,message_id,entities=ents)
        return True

    async def w_remove_warning_reply(DICS,tuid):
        chat_id = DICS['chat_id']
        okicon = DICS['okicon']
        message_id = DICS['message_id']
        reset_user(tuid,chat_id)
        fn = await getname(client,tuid)
        text = tx(f"اخطار 「 {fn} 」 با موفقیت حذف شد. {okicon}",2)
        ents = await build_mention_entities(client,[(fn,tuid)],text,2)
        await send_message(DICS,text,message_id,entities=ents)
        return True

    async def w_remove_silent_reply(DICS,tuid):
        GROUP = DICS['GROUP']
        okicon = DICS['okicon']
        message_id = DICS['message_id']
        tus = str(tuid)
        fn = await getname(client,tuid)
        if tus in GROUP['silent_list']:
            GROUP['silent_list'].pop(tus)
            GROUP.get('silent_until',{}).pop(tus,None)
            log(GROUP,DICS['sender_id'],f'حذف سکوت {tuid}')
            text = tx(f"کاربر 「 {fn} 」 از لیست سکوت با موفقیت حذف شد. {okicon}",2)
        else:
            text = tx(f"کاربر 「 {fn} 」 در لیست سکوت یافت نشد. {okicon}",2)
        ents = await build_mention_entities(client,[(fn,tuid)],text,2)
        await send_message(DICS,text,message_id,entities=ents)
        return True

    async def w_remove_exempt_reply(DICS,tuid):
        GROUP = DICS['GROUP']
        okicon = DICS['okicon']
        message_id = DICS['message_id']
        tus = str(tuid)
        fn = await getname(client,tuid)
        if tus in GROUP['exempt_list']:
            GROUP['exempt_list'].pop(tus)
            text = tx(f"کاربر 「 {fn} 」 از لیست معاف با موفقیت حذف شد. {okicon}",2)
        else:
            text = tx(f"کاربر 「 {fn} 」 در لیست معاف یافت نشد. {okicon}",2)
        ents = await build_mention_entities(client,[(fn,tuid)],text,2)
        await send_message(DICS,text,message_id,entities=ents)
        return True

    async def w_remove_kill_reply(DICS,tuid):
        chat_id = DICS['chat_id']
        GROUP = DICS['GROUP']
        okicon = DICS['okicon']
        message_id = DICS['message_id']
        tus = str(tuid)
        fn = await getname(client,tuid)
        if tus in GROUP['black_list']:
            if GROUP['black_list'].pop(tus)[1] == 0:
                try:await client.edit_permissions(chat_id,tuid)
                except Exception as e:print('خطا در رفع بن:',e)
            text = tx(f"کاربر 「 {fn} 」 از لیست کیل با موفقیت حذف شد. {okicon}",2)
        else:
            text = tx(f"کاربر 「 {fn} 」 در لیست کیل یافت نشد. {okicon}",2)
        ents = await build_mention_entities(client,[(fn,tuid)],text,2)
        await send_message(DICS,text,message_id,entities=ents)
        return True

    async def w_message_length(DICS,tuid):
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
                await send_message(DICS,tx(f"طول پیام : {len(rmsg.message)}"),message_id)
            else:
                await send_message(DICS,tx(f"پیام یافت نشد. {okicon}",2),message_id)
        except:
            await send_message(DICS,tx(f"پیام یافت نشد. {okicon}",2),message_id)
        return True

    async def w_message_infos(DICS,tuid):
        chat_id = DICS['chat_id']
        message_id = DICS['message_id']
        reply_id = DICS.get('is_reply',None)
        if not reply_id:
            await send_message(DICS,tx(f"روی پیام مورد نظر ریپلای کنید. {DICS['okicon']}",2),message_id)
            return True
        try:
            rmsg = await client.get_messages(chat_id,ids=reply_id)
            if rmsg:
                info = json.dumps(str(rmsg),ensure_ascii=False)
                await send_message(DICS,info,message_id)
            else:
                await send_message(DICS,tx(f"پیام یافت نشد. {DICS['okicon']}",2),message_id)
        except:
            await send_message(DICS,tx(f"پیام یافت نشد. {DICS['okicon']}",2),message_id)
        return True

    async def w_set_nickname_reply(DICS,tuid,arg=None):
        chat_id = DICS['chat_id']
        okicon = DICS['okicon']
        message_id = DICS['message_id']
        ckey = str(chat_id)
        tus = str(tuid)
        if not arg:
            await send_message(DICS,tx(f"لقب خالی است. {okicon}",2),message_id)
            return True
        if ckey not in USERS:USERS[ckey] = {}
        if tus not in USERS[ckey]:USERS[ckey][tus] = [0,0,arg,'ناشناس']
        else:USERS[ckey][tus][2] = arg
        await send_message(DICS,tx(f"لقب ثبت شد. {okicon}",2),message_id)
        return True

    async def w_set_info_reply(DICS,tuid,arg=None):
        chat_id = DICS['chat_id']
        okicon = DICS['okicon']
        message_id = DICS['message_id']
        ckey = str(chat_id)
        tus = str(tuid)
        if not arg:
            await send_message(DICS,tx(f"اصل خالی است. {okicon}",2),message_id)
            return True
        if ckey not in USERS:USERS[ckey] = {}
        if tus not in USERS[ckey]:USERS[ckey][tus] = [0,0,'بدون لقب',arg]
        else:USERS[ckey][tus][3] = arg
        await send_message(DICS,tx(f"اصل ثبت شد. {okicon}",2),message_id)
        return True

    async def w_remove_nickname_reply(DICS,tuid):
        chat_id = DICS['chat_id']
        okicon = DICS['okicon']
        message_id = DICS['message_id']
        ckey = str(chat_id)
        tus = str(tuid)
        if ckey not in USERS:USERS[ckey] = {}
        if tus not in USERS[ckey]:USERS[ckey][tus] = [0,0,'بدون لقب','ناشناس']
        else:USERS[ckey][tus][2] = 'بدون لقب'
        await send_message(DICS,tx(f"لقب با موفقیت حذف شد. {okicon}",2),message_id)
        return True

    async def w_remove_info_reply(DICS,tuid):
        chat_id = DICS['chat_id']
        okicon = DICS['okicon']
        message_id = DICS['message_id']
        ckey = str(chat_id)
        tus = str(tuid)
        if ckey not in USERS:USERS[ckey] = {}
        if tus not in USERS[ckey]:USERS[ckey][tus] = [0,0,'بدون لقب','ناشناس']
        else:USERS[ckey][tus][3] = 'ناشناس'
        await send_message(DICS,tx(f"اصل با موفقیت حذف شد. {okicon}",2),message_id)
        return True

    async def w_set_rules_reply(DICS,tuid):
        chat_id = DICS['chat_id']
        GROUP = DICS['GROUP']
        okicon = DICS['okicon']
        message_id = DICS['message_id']
        reply_id = DICS.get('is_reply',None)
        if not reply_id:
            await send_message(DICS,tx(f"روی پیام مورد نظر ریپلای کنید. {okicon}",2),message_id)
            return True
        try:
            rmsg = await client.get_messages(chat_id,ids=reply_id)
            if rmsg and rmsg.message:
                GROUP['rols'] = rmsg.message
                await send_message(DICS,tx(f"قوانین با موفقیت تنظیم شد. {okicon}",2),message_id)
            else:
                await send_message(DICS,tx(f"پیام یافت نشد. {okicon}",2),message_id)
        except:
            await send_message(DICS,tx(f"پیام یافت نشد. {okicon}",2),message_id)
        return True

    async def w_set_banner_reply(DICS,tuid):
        chat_id = DICS['chat_id']
        GROUP = DICS['GROUP']
        okicon = DICS['okicon']
        message_id = DICS['message_id']
        reply_id = DICS.get('is_reply',None)
        if not reply_id:
            await send_message(DICS,tx(f"روی پیام مورد نظر ریپلای کنید. {okicon}",2),message_id)
            return True
        try:
            rmsg = await client.get_messages(chat_id,ids=reply_id)
            media = getattr(rmsg,'media',None) if rmsg else None
            photo = getattr(media,'photo',None) if media is not None and type(media).__name__ == 'MessageMediaPhoto' else None
            caption = (getattr(rmsg,'message','') or '') if rmsg else ''
            if photo is not None and type(photo).__name__ == 'Photo':
                GROUP['baner'] = caption
                GROUP['baner_msg'] = reply_id
                GROUP['baner_photo'] = {'id':photo.id,'access_hash':photo.access_hash,'file_reference':base64.b64encode(photo.file_reference or b'').decode(),'dc_id':getattr(photo,'dc_id',1)}
                await send_message(DICS,tx(f"بنر با موفقیت تنظیم شد. {okicon}",2),message_id)
            elif caption:
                GROUP['baner'] = caption
                if 'baner_photo' in GROUP:del GROUP['baner_photo']
                if 'baner_msg' in GROUP:del GROUP['baner_msg']
                await send_message(DICS,tx(f"بنر با موفقیت تنظیم شد. {okicon}",2),message_id)
            else:
                await send_message(DICS,tx(f"پیام یافت نشد. {okicon}",2),message_id)
        except:
            await send_message(DICS,tx(f"پیام یافت نشد. {okicon}",2),message_id)
        return True


    return {'promote_fulladmin':promote_fulladmin, 'promote_owner':promote_owner, 'demote_admin':demote_admin, 'w_leave_group':w_leave_group, 'w_delete_charge':w_delete_charge, 'w_promote_fulladmin':w_promote_fulladmin, 'w_promote_owner':w_promote_owner, 'w_demote_admin':w_demote_admin, 'w_clear_fulladmins':w_clear_fulladmins, 'w_clear_blacklist':w_clear_blacklist, 'w_clear_all_warnings':w_clear_all_warnings, 'w_show_charge':w_show_charge, 'w_ban_reply':w_ban_reply, 'w_pin_reply':w_pin_reply, 'w_promote_admin_reply':w_promote_admin_reply, 'w_demote_admin_reply':w_demote_admin_reply, 'w_silent_reply':w_silent_reply, 'w_exempt_reply':w_exempt_reply, 'w_kill_reply':w_kill_reply, 'w_warning_reply':w_warning_reply, 'w_status_reply':w_status_reply, 'w_unban_reply':w_unban_reply, 'w_remove_warning_reply':w_remove_warning_reply, 'w_remove_silent_reply':w_remove_silent_reply, 'w_remove_exempt_reply':w_remove_exempt_reply, 'w_remove_kill_reply':w_remove_kill_reply, 'w_message_length':w_message_length, 'w_message_infos':w_message_infos, 'w_set_nickname_reply':w_set_nickname_reply, 'w_set_info_reply':w_set_info_reply, 'w_remove_nickname_reply':w_remove_nickname_reply, 'w_remove_info_reply':w_remove_info_reply, 'w_set_rules_reply':w_set_rules_reply, 'w_set_banner_reply':w_set_banner_reply}
