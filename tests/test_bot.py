"""Runs the real bot code against a fake Soroush client: python -m unittest discover tests"""
import asyncio, json, os, sys, tempfile, unittest
from datetime import timedelta
from types import SimpleNamespace as NS

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
os.chdir(tempfile.mkdtemp())
open('creator.txt', 'w').write('1')
open('config.ini', 'w').write('[bot]\ndeveloper_id = 12345678\n[panel]\nenabled = no\n')
sys.path[:0] = [os.path.join(ROOT, 'splusthon'), os.path.join(ROOT, 'a_souroushManager')]
import bot.app as main
from bot import textapi
from splusthon import events, errors, helpers
from splusthon.tl import types

CREATOR, BOT, USER, OTHER, CHAT = 1, 999, 50, 51, -1001234567890


def mkuser(**k): return types.User(user_type=None, **k)


class FakeClient:
    def __init__(self, *a, **k):
        self.loop, self.handlers, self.calls, self.sent = asyncio.new_event_loop(), {}, [], []
        self.messages, self.fail, self.not_member, self.session = {}, set(), set(), NS(save=lambda: '')
        self.admin, self.dialogs, self.unsupported, self.hidden = True, [], False, 0
        FakeClient.last = self

    def start(self, **k): pass
    def run_until_disconnected(self): pass
    def on(self, builder):
        def deco(f):
            self.handlers[type(builder).__name__] = f
            return f
        return deco

    async def get_me(self): return mkuser(id=BOT)
    async def get_entity(self, x):
        if x == CHAT: return NS(id=1, title='Hhh')
        return mkuser(id=int(x) if str(x).lstrip('-').isdigit() else USER, first_name=f'n{x}')
    async def iter_dialogs(self):
        for d in self.dialogs: yield d
    async def get_participants(self, *a, **k):
        r = helpers.TotalList(mkuser(id=i) for i in (USER, 52)); r.total = 2 + self.hidden
        return r
    async def get_input_entity(self, x):
        return types.InputPeerChannel(1, 1) if x == CHAT else types.InputPeerUser(x, 1)
    async def get_permissions(self, chat, user): return NS(is_admin=self.admin, delete_messages=self.admin)
    async def get_messages(self, chat, ids): return self.messages.get(ids)
    async def iter_participants(self, *a, **k):
        yield mkuser(id=77, first_name='adm')

    async def send_message(self, chat, text='', **k):
        self.sent.append((chat, text, k))
        return NS(id=1000 + len(self.sent))

    async def __call__(self, req):
        self.calls.append((type(req).__name__, req))
        if type(req).__name__ == 'GetParticipantRequest':
            if self.unsupported: raise errors.RPCError(req, 'NOT_SUPPORTED', 422)
            if req.participant in self.not_member: raise errors.UserNotParticipantError(req)
            return NS(participant=None)

    def __getattr__(self, name):
        if name not in ('edit_permissions', 'edit_admin', 'kick_participant', 'delete_messages',
                        'pin_message', 'unpin_message', 'send_file'):
            raise AttributeError(name)  # like the real client: no ban_member / get_admins
        async def call(*a, **k):
            if name in self.fail: raise errors.ChatAdminRequiredError(None)
            self.calls.append((name, a, k))
        return call


main.SoroushClient = FakeClient
real_sleep, ticks = asyncio.sleep, []


async def fake_sleep(sec):
    # the 5s timer loop only advances when a test sets `ticks`
    while sec == 5 and not ticks: await real_sleep(0)
    await real_sleep(0)
main.asyncio.sleep = fake_sleep


def boot():
    main.db.groups._cache, main.db.users._cache = {}, {}
    main.SPK.clear()
    main.main()
    return FakeClient.last


class Bot(unittest.TestCase):
    def setUp(self):
        self.c = boot()
        self.mid = 0
        self.say(CREATOR, 'فعال')
        self.g = main.GROUPS[str(CHAT)]
        self.g['owner'] = CREATOR
        self.g['timeout'] = main.utils.get_iran_timestamp() + 86400
        self.c.sent.clear(); self.c.calls.clear()

    def tearDown(self):
        for t in asyncio.all_tasks(self.c.loop): t.cancel()
        self.run_(real_sleep(0)); self.run_(real_sleep(0))
        self.c.loop.close()

    def event(self, uid, text, reply=None, media=None, entities=None, fwd=None, private=False, edit=False, out=False):
        self.mid += 1
        msg = NS(id=self.mid, message=text, media=media, entities=entities, fwd_from=fwd, sender_id=uid,
                 reply_to=NS(reply_to_msg_id=reply) if reply else None, document=None, is_reply=bool(reply), edit_hide=False)
        async def reply_message(): return self.c.messages.get(reply)
        msg.get_reply_message = reply_message
        self.c.messages[self.mid] = msg
        cls = events.MessageEdited.Event if edit else NS
        ev = cls.__new__(cls)
        ev.__dict__.update(message=msg, chat_id=uid if private else CHAT)
        if edit:
            msg.out,msg.is_group,msg.is_private=out,not private,private
        else:
            ev.__dict__.update(sender_id=uid, id=self.mid, is_group=not private, is_private=private, out=out, input_chat=None)
            async def gs(): return mkuser(id=uid)
            async def gi(): return None
            ev.get_sender, ev.get_input_chat = gs, gi
        return ev

    def run_(self, coro): return self.c.loop.run_until_complete(coro)

    def say(self, uid, text, **k):
        n = len(self.c.sent)
        self.run_(self.c.handlers['NewMessage'](self.event(uid, text, **k)))
        return '\n'.join(s[1] for s in self.c.sent[n:])

    def names(self): return [c[0] for c in self.c.calls]

    def banned(self, uid):
        return any(c[0] == 'edit_permissions' and c[1] == (CHAT, uid) and c[2].get('view_messages') is False for c in self.c.calls)

    def test_random_tag_without_history(self):
        async def participants(*args, **kwargs):
            return [mkuser(id=USER,first_name='😀علی',access_hash=1),
                    mkuser(id=USER,first_name='😀علی',access_hash=1),
                    mkuser(id=BOT,first_name='ربات',access_hash=1)]
        self.c.get_participants=participants
        self.assertIn('😀علی',self.say(CREATOR,'تگ تصادفی'))
        entities=self.c.sent[-1][2]['formatting_entities']
        self.assertEqual(len(entities),1)
        self.assertEqual(entities[0].length,5)
        self.assertIn('دقیقه',self.say(CREATOR,'تگ تصادفی'))

    def test_tag_permissions_and_cancel(self):
        self.assertNotIn('چه افرادی',self.say(USER,'تگ'))
        self.assertNotIn('چه افرادی',self.say(77,'تگ'))
        self.g['full_admins'][str(OTHER)]='manager'
        self.assertIn('چه افرادی',self.say(OTHER,'تگ'))
        self.assertIn('متوقف',self.say(OTHER,'لغو تگ'))
        self.assertFalse(self.say(OTHER,'۴'))
        self.c.hidden=298
        self.assertIn('۳۰۰',self.say(OTHER,'تگ همه'))

    def test_role_recheck(self):
        self.g['full_admins'][str(OTHER)]='manager'
        self.say(OTHER,'تگ')
        self.g['full_admins'].clear()
        self.assertFalse(self.say(OTHER,'۴'))
        self.say(CREATOR,'میوت ۱۰ دقیقه')
        self.assertNotIn('edit_permissions',self.names())

    def test_arena_recovery(self):
        game=main.arena.Arena(':memory:')
        self.addCleanup(game.sql.close)
        game.play(1,1,USER,'پیو من',now=10000)
        with game.sql:game.sql.execute('UPDATE players SET hp=1')
        self.assertIn('کیل',game.play(1,2,OTHER,'شلیک',USER,10000))
        end=game.player(USER)['revive']
        self.assertIn(end,range(10600,10901,60))
        game.due(end-1)
        self.assertEqual(game.player(USER)['hp'],0)
        game.due(end)
        game.due(end+1)
        self.assertEqual(game.player(USER)['points'],5)
        self.assertEqual(game.player(OTHER)['points'],25)
        self.assertIn('محافظ',game.play(2,2,OTHER,'شلیک',USER,end+1))

    def test_subscription_code(self):
        self.free()
        code=self.say(CREATOR,f'صدور کد {CHAT} ۳۰',private=True).splitlines()[-1]
        self.assertIn('فعال شد',self.say(USER,code,private=True))
        self.assertIn('نامعتبر',self.say(USER,code,private=True))

    def test_no_role_on_failed_promotion(self):
        self.say(USER,'پیام')
        mid=self.mid
        self.c.fail.add('edit_admin')
        self.say(CREATOR,'ویژه',reply=mid)
        self.say(CREATOR,'ارتقا',reply=mid)
        self.say(CREATOR,'مالک',reply=mid)
        self.assertNotIn(str(USER),self.g['full_admins'])
        self.assertNotIn(str(USER),self.g['admins'])
        self.assertEqual(self.g['owner'],CREATOR)

    def test_promote_and_revoke(self):
        self.say(USER,'پیام')
        mid=self.mid
        self.say(CREATOR,'ویژه',reply=mid)
        self.assertIn(str(USER),self.g['full_admins'])
        self.assertIn('چه افرادی',self.say(USER,'تگ'))
        self.say(CREATOR,'برکناری',reply=mid)
        self.assertNotIn(str(USER),self.g['full_admins'])
        self.assertNotIn('چه افرادی',self.say(USER,'تگ'))

    def test_timed_silence(self):
        self.say(USER,'پیام')
        mid=self.mid
        self.say(OTHER,'سکوت ۵ دقیقه',reply=mid)
        self.assertFalse(self.g['silent_list'])
        self.assertIn('فعال شد',self.say(CREATOR,'سکوت ۵ دقیقه',reply=mid))
        self.say(USER,'پیام')
        self.g['silent_until'][str(USER)]=1
        self.say(USER,'پیام')
        self.assertFalse(self.g['silent_list'])
        self.assertEqual(self.names(),['delete_messages'])
        self.say(CREATOR,'سکوت ۱ روز',reply=mid)
        self.say(CREATOR,'حذف سکوت',reply=mid)
        self.assertFalse(self.g['silent_until'])

    def test_edit_cannot_charge(self):
        self.free()
        self.say(CREATOR,'شارژ گروه 30',edit=True)
        self.assertFalse(self.g['timeout'])
        self.say(USER,'https://x.com',edit=True)
        self.assertIn('delete_messages',self.names())

    def test_polls_and_quiz(self):
        self.free()
        self.say(USER,'نظرسنجی کجا؟ | شمال | جنوب')
        self.assertNotIn('poll',self.g)
        self.say(CREATOR,'نظرسنجی کجا؟ | شمال | جنوب')
        self.say(USER,'رای ۱')
        self.say(USER,'رأی ۲')
        self.assertIn('جنوب — 1',self.say(CREATOR,'پایان رای'))
        self.say(USER,'مسابقه')
        self.assertIn('درست',self.say(USER,'جواب '+str(self.g['quiz']['answer'])))

    def test_guard_locks(self):
        self.say(CREATOR,'قفل شب ۲۳:۳۰ ۰۷:۰۰')
        self.assertEqual(self.g['night'],[1410,420])
        self.say(CREATOR,'قفل شب خاموش')
        self.say(CREATOR,'قفل اضطراری ۵')
        self.say(USER,'پیام')
        self.say(77,'پیام مدیر')
        self.assertEqual(self.names(),['delete_messages'])

    def test_slow_and_report(self):
        self.say(CREATOR,'حالت آهسته ۱۰')
        self.say(USER,'الف')
        mid=self.mid
        self.say(USER,'ب')
        self.assertIn('delete_messages',self.names())
        self.say(OTHER,'گزارش تبلیغ',reply=mid)
        self.assertIn(f'#{mid}',self.say(CREATOR,'گزارش‌های باز'))
        self.say(CREATOR,f'بستن گزارش {mid}')
        self.assertFalse(self.g['open_reports'])

    def test_raid_and_permissions(self):
        self.assertIn('حذف پیام • دارد',self.say(CREATOR,'بررسی دسترسی'))
        self.say(CREATOR,'ضد هجوم روشن')
        event=NS(chat_id=CHAT,action_message=None,user_joined=True,user_added=False,user_ids=list(range(50,60)))
        self.run_(self.c.handlers['ChatAction'](event))
        self.assertEqual(len(self.g['raid_members']),10)
        self.say(USER,'',media=types.MessageMediaPhoto())
        self.assertEqual(self.names(),['delete_messages'])

    def test_arena_items_and_persistence(self):
        with tempfile.TemporaryDirectory() as root:
            path=os.path.join(root,'arena.db')
            game=main.arena.Arena(path)
            game.play(1,1,USER,'جایزه روزانه',now=1700000000)
            game.play(1,2,OTHER,'پیو من',now=1700000000)
            game.play(1,3,USER,'خرید معجون',now=1700000000)
            game.play(1,4,USER,'هدیه معجون',OTHER,1700000001)
            game.sql.close()
            game=main.arena.Arena(path)
            self.addCleanup(game.sql.close)
            self.assertIn('فردا',game.play(2,1,USER,'جایزه روزانه',now=1700000002))
            self.assertEqual(game.player(OTHER)['potion'],1)
            self.assertEqual(game.player(USER)['spent'],12)

    def test_arena_cooperation(self):
        game=main.arena.Arena(':memory:')
        self.addCleanup(game.sql.close)
        game.play(1,1,USER,'دانجن',now=1700000000)
        game.play(1,2,USER,'حمله',now=1700000001)
        for i in range(3,14):
            game.play(1,i,OTHER,'حمله',now=1700000000+i*31)
        self.assertEqual(game.player(USER)['points'],16)
        self.assertEqual(game.player(OTHER)['bosses'],1)

    def test_activation(self):
        self.assertEqual(dict(self.g['admins']), {'77': 'adm'})
        self.assertEqual([k for k in main.USERS], [str(CHAT)])
        self.assertEqual(self.g['setting'][15], '0')

    def test_ban_really_bans_and_reports_failure(self):
        self.say(USER, 'متن'); mid = self.mid
        self.assertIn('با موفقیت بن شد', self.say(CREATOR, 'بن', reply=mid))
        self.assertTrue(self.banned(USER))
        self.assertEqual(self.g['actions']['bans'], 1)
        self.c.fail.add('edit_permissions')
        self.assertIn('بن نشد', self.say(CREATOR, 'بن', reply=mid))
        self.assertEqual(self.g['actions']['bans'], 1)

    def test_active_user_is_not_banned_on_first_link(self):
        for _ in range(10): self.say(USER, f'پیام {_}')
        self.assertIn('1/3', self.say(USER, 'https://x.com'))
        self.assertFalse(self.banned(USER))
        self.say(USER, 'https://x.com')
        self.assertIn('3/3', self.say(USER, 'https://x.com'))
        self.assertTrue(self.banned(USER))
        self.assertEqual(self.names().count('delete_messages'), 3)
        self.assertEqual(main.USERS[str(CHAT)][str(USER)][0], 10)

    def test_hidden_link_and_media_count(self):
        ent = [types.MessageEntityTextUrl(0, 4, 'https://x.com')]
        self.assertIn('لینک', self.say(USER, 'سلاا', entities=ent))
        self.say(USER, '', media=types.MessageMediaPhoto())
        self.assertEqual(self.g['messages'], 1)

    def test_nickname_keeps_stats(self):
        for i in range(4): self.say(USER, f'پیام {i}')
        self.say(CREATOR, 'تنظیم لقب شیر جنگل', reply=self.mid)
        self.assertEqual(main.USERS[str(CHAT)][str(USER)][:3], [4, 0, 'شیر جنگل'])

    def test_remove_warning_keeps_stats(self):
        self.say(USER, 'پیام'); mid = self.mid
        self.say(CREATOR, 'اخطار', reply=mid)
        self.assertEqual(main.USERS[str(CHAT)][str(USER)][1], 1)
        self.say(CREATOR, 'حذف اخطار', reply=mid)
        self.assertEqual(main.USERS[str(CHAT)][str(USER)][:2], [1, 0])

    def test_toggles_that_were_unreachable(self):
        self.say(CREATOR, 'بن لینک خاموش'); self.assertEqual(self.g['locks_ban'][8], '0')
        self.say(CREATOR, 'اخطار لینک خاموش'); self.assertEqual(self.g['locks_warning_show'][8], '0')
        self.say(CREATOR, 'جوین اجباری خاموش'); self.assertEqual(self.g['setting'][14], '0')
        self.say(CREATOR, 'سخنگو بی ادب روشن'); self.assertEqual(textapi.typespeak, 'rude')
        self.say(CREATOR, 'تنظیم اخطار لینک 5'); self.assertEqual(self.g['locks_warning'][8], '5')

    def test_forced_join(self):
        self.g['channels'] = {'@c': -1005}
        self.c.not_member.add(USER)
        self.assertIn('@c', self.say(USER, 'تاس'))
        self.assertNotIn('@c', self.say(OTHER, 'تاس'))
        self.say(CREATOR, 'حذف جوین اجباری @c'); self.assertEqual(dict(self.g['channels']), {})

    def test_membership_when_server_hides_participants(self):
        self.g['channels'] = {'@c': -1005}
        self.c.unsupported = True; main.checkjoins.clear()
        self.assertIn('@c', self.say(OTHER, 'تاس')); self.assertNotIn('@c', self.say(USER, 'تاس'))
        self.c.hidden = 5; main.checkjoins.clear()
        self.g['channels'] = {'@d': -1006}
        self.assertNotIn('@d', self.say(OTHER, 'تاس'))

    def test_timers(self):
        self.say(CREATOR, 'تایمر 10 - 2\nقوانین')
        step = self.g['AUTOS'][0]
        for _ in range(3):
            step['PERTIME']['old'] -= 10
            self.tick()
        self.assertEqual(len([s[1] for s in self.c.sent if 'احترام به کاربران' in s[1]]), 2)
        self.assertEqual(len(self.g['AUTOS']), 0)

    def tick(self):
        ticks.append(1)
        self.run_(real_sleep(0)); self.run_(real_sleep(0))
        ticks.clear()
        async def spin():
            for _ in range(50): await real_sleep(0)
        self.run_(spin())

    def test_charge_expiry(self):
        self.g['timeout'] = 5
        self.tick()
        self.assertTrue(self.g['state'])
        self.assertFalse(self.g['timeout'])
        self.assertEqual(sum('تمام شد' in s[1] for s in self.c.sent), 1)

    def free(self):
        self.g['timeout'] = False

    def test_free_plan(self):
        self.free()
        self.say(USER, 'https://x.com')
        self.assertEqual(self.names(), ['delete_messages'])
        self.assertIn(self.say(USER, 'سلام'), main.FREE_ANSWERS['سلام'])
        self.assertIn('⬤', self.say(USER, 'تاس'))
        self.assertIn('لقبت', self.say(USER, 'لقب'))
        self.assertIn('مقامت', self.say(USER, 'مقامم'))
        self.say(USER, 'پیام'); self.assertIn('گزارش شما ارسال شد', self.say(USER, 'گزارش', reply=self.mid))
        self.say(CREATOR, 'سخنگو بی ادب روشن'); self.assertEqual(textapi.typespeak, 'rude'); textapi.typespeak = 'polit'
        self.assertIn('حذف خودکار لینک', self.say(USER, 'راهنما'))
        self.say(USER, 'پیام'); mid = self.mid
        self.c.calls.clear()
        for cmd in ('بن', 'میوت 10 دقیقه', 'فیلتر بد', 'تایمر 10\nسلام', 'ضد تبچی روشن', 'اسپم بسته'):
            out = self.say(CREATOR, cmd, reply=mid)
            self.assertIn('اشتراک ویژه', out, cmd) if cmd != 'اسپم بسته' else None
        self.assertEqual((self.c.calls, list(self.g['AUTOS']), self.g['setting'][4], self.g['locks'][16]), ([], [], '0', '1'))
        self.say(CREATOR, 'لینک باز'); self.say(USER, 'https://x.com')
        self.assertEqual(self.names(), [])
        self.say(CREATOR, 'سخنگو خاموش'); self.assertEqual(self.say(USER, 'سلام'), '')

    def test_only_main_admin_can_subscribe(self):
        self.free()
        self.g['owner'] = OTHER
        self.say(OTHER, 'شارژ گروه 30'); self.assertFalse(self.g['timeout'])
        self.say(OTHER, f'اشتراک {CHAT} 30', private=True); self.assertFalse(self.g['timeout'])
        for bad in ('0', '-5', '99999', 'x'):
            self.say(CREATOR, f'شارژ گروه {bad}'); self.assertFalse(self.g['timeout'], bad)
        self.say(CREATOR, 'شارژ گروه 30'); self.assertTrue(self.g['timeout'])
        self.assertIn('رایگان', self.say(CREATOR, f'قطع اشتراک {CHAT}', private=True)); self.assertFalse(self.g['timeout'])
        self.assertIn('ویژه', self.say(CREATOR, f'اشتراک {CHAT} 10', private=True)); self.assertTrue(self.g['timeout'])
        self.assertIn('درست بنویسید', self.say(CREATOR, 'اشتراک 5', private=True))

    def test_auto_activation(self):
        main.GROUPS.clear(); self.c.admin = False
        added = NS(chat_id=CHAT, user_joined=False, user_added=True, user_ids=[BOT], input_chat=None)
        async def gi(): return None
        added.get_input_chat = gi
        self.run_(self.c.handlers['ChatAction'](added))
        self.assertIn('ادمین کنید', self.c.sent[-1][1]); self.assertEqual(len(main.GROUPS), 0)
        self.c.admin = True
        self.say(OTHER, 'شروع')
        self.assertFalse(main.GROUPS[str(CHAT)]['timeout']); self.assertTrue(main.GROUPS[str(CHAT)]['state'])
        self.assertIn('فعال است', self.say(USER, 'شروع'))
        g = main.GROUPS[str(CHAT)]
        self.assertEqual(g['name'], 'Hhh')
        g.update(state=False, left=True); self.run_(self.c.handlers['ChatAction'](added)); self.assertTrue(g['state'])
        g.update(state=False); self.run_(self.c.handlers['ChatAction'](added)); self.assertFalse(g['state'])

    def test_expiry_reopens_antitabchi_group(self):
        self.say(CREATOR, 'ضد تبچی روشن'); self.g['timeout'] = 5; self.tick()
        self.assertEqual(self.g['setting'][4], '0')
        self.assertEqual(self.c.calls[-1][2], {'send_messages': True})

    def test_panel(self):
        import aiohttp
        from bot import panel
        calls = []
        async def rec(*a): calls.append(a)
        api = NS(groups=lambda: [{'id': '-1', 'name': '<script>x', 'active': True, 'premium': True, 'plan': 'p', 'messages': 3}],
                 stats=lambda: {}, subscribe=rec, cancel=rec, toggle=rec, broadcast=rec)
        async def go():
            runner = await panel.start('127.0.0.1', 0, 'رمز', api)
            url = 'http://127.0.0.1:%d' % runner.addresses[0][1]
            async with aiohttp.ClientSession(cookie_jar=aiohttp.CookieJar(unsafe=True)) as s:
                async with s.post(url + '/subscribe', data={'gid': '-1', 'days': '5'}) as r: self.assertTrue(r.url.path == '/login')
                self.assertEqual(calls, [])
                async with s.post(url + '/login', data={'password': 'x'}) as r: self.assertEqual(r.status, 403)
                async with s.post(url + '/login', data={'password': 'رمز'}) as r: self.assertIn('&lt;script&gt;x', await r.text())
                async with s.post(url + '/subscribe', data={'gid': '-1', 'days': '5'}) as r: self.assertEqual(r.status, 200)
                async with s.post(url + '/subscribe', data={'gid': '-1', 'days': 'z'}) as r: self.assertEqual(r.status, 400)
                self.assertEqual(calls, [('-1', 5)])
                async with s.post(url + '/logout'): pass
                for _ in range(5): await (await s.post(url + '/login', data={'password': 'x'})).release()
                async with s.post(url + '/login', data={'password': 'رمز'}) as r: self.assertEqual(r.status, 429)
            await runner.cleanup()
        self.run_(go())

    def test_mute_kick_unpin(self):
        self.say(USER, 'پیام'); mid = self.mid
        self.assertIn('میوت شد', self.say(CREATOR, 'میوت 10 دقیقه', reply=mid))
        call = self.c.calls[-1]
        self.assertEqual((call[1][1:], call[2]), ((USER, timedelta(minutes=10)), {'send_messages': False}))
        self.say(CREATOR, 'میوت @x 2 ساعت'); self.assertEqual(self.c.calls[-1][1][2], timedelta(hours=2))
        self.assertIn('نامعتبر', self.say(CREATOR, 'میوت abc', reply=mid))
        self.say(CREATOR, 'اخراج', reply=mid); self.assertEqual(self.c.calls[-1][0], 'kick_participant')
        self.say(CREATOR, 'آنپین', reply=mid); self.assertEqual(self.c.calls[-1][0], 'unpin_message')

    def test_spam_is_per_sender(self):
        self.say(CREATOR, 'اسپم بسته')
        for uid in range(60, 70): self.assertNotIn('اسپم', self.say(uid, 'درود'))
        for _ in range(4): self.say(USER, 'تبلیغ')
        self.assertIn('اسپم', self.say(USER, 'تبلیغ'))

    def test_help_and_speaker(self):
        # سخنگوی متصل به API طبق درخواست مالک کامنت شده؛ راهنما هست ولی سخنگو جواب نمی‌دهد
        self.assertNotIn('همگانی', self.say(USER, 'راهنما'))
        self.assertIn('همگانی', self.say(CREATOR, 'راهنما'))
        self.assertEqual(self.say(USER, 'سلام بچه ها'), '')
        self.assertEqual(self.say(USER, 'ربات بگو سلام'), '')

    def test_own_and_anonymous_messages_ignored(self):
        self.say(BOT, 'https://x.com', out=True); self.say(CHAT, 'https://x.com')
        self.assertEqual(self.c.calls, [])

    def test_entities_follow_font_and_emoji(self):
        self.g['types']['font'] = 'kesh'
        self.g['admins'] = {'5': '😀علی'}
        self.say(CREATOR, 'لیست ادمین')
        _, text, k = self.c.sent[-1]
        e = k['formatting_entities'][0]
        raw = text.encode('utf-16-le')[e.offset * 2:(e.offset + e.length) * 2].decode('utf-16-le')
        self.assertTrue(raw.startswith('😀ع') and raw.rstrip('ـ').endswith('ی'), raw)

    def test_speaker_disabled(self):
        # بلوک سخنگو طبق درخواست مالک کامنت شده؛ ربات بگو و متادیتای آن اجرا نمی‌شوند
        self.assertEqual(self.say(CREATOR, 'ربات بگو سلام ۲&مهم&۲ و ۶&سایت&۶(https://a.com)'), '')

    def test_long_message_split(self):
        self.g['rols'] = ('خط قانون\n' * 1200)
        self.say(CREATOR, 'قوانین')
        self.assertEqual(len(self.c.sent), 3)
        self.assertTrue(all(len(s[1]) <= 4000 for s in self.c.sent))

    def test_service_events(self):
        act = lambda **k: NS(**{**dict(chat_id=CHAT, action_message=NS(id=9), user_joined=False, user_added=False, user_left=False,
              user_kicked=False, new_title=None, new_photo=False, new_pin=False, unpin=False, created=False, user_ids=[USER], user_id=USER, _kicked_by=None), **k})
        h = self.c.handlers['ChatAction']
        self.say(CREATOR, 'سخنگو خاموش'); self.c.sent.clear()
        self.run_(h(act(user_joined=True))); self.assertIn('خوش آمدی', self.c.sent[-1][1])
        self.say(CREATOR, 'خوشامدگویی خاموش'); self.say(CREATOR, 'جوین تکراری بسته'); self.c.sent.clear()
        self.run_(h(act(user_left=True))); self.c.sent.clear()
        self.run_(h(act(user_joined=True))); self.assertIn('جوین تکراری', self.c.sent[-1][1])
        self.run_(h(act(user_left=True, user_id=BOT))); self.assertFalse(self.g['state'])

    def test_antitabchi_code(self):
        self.say(CREATOR, 'ضد تبچی روشن')
        code = '#' + str(CHAT)[::3]
        self.assertTrue(any(code in s[1] for s in self.c.sent))
        self.assertIn('تایید', self.say(USER, code, private=True))
        self.assertEqual(self.c.calls[-1][2], {'is_admin': False, 'invite_users': True})
        self.c.not_member.add(OTHER)
        self.assertIn('اول عضو', self.say(OTHER, code, private=True))

    def test_private_admin_and_broadcast(self):
        self.assertIn(str(CHAT), self.say(CREATOR, 'گروه ها', private=True))
        self.say(CREATOR, 'همگانی سلام همه', private=True)
        self.assertIn((CHAT, 'سلام همه'), [s[:2] for s in self.c.sent])
        self.assertIn('ادمین کنید', self.say(USER, 'سلام', private=True))
        for uid in (USER, main.CODER):
            for cmd in ('همگانی هک', 'گروه ها', 'بکاپ'): self.assertEqual(self.say(uid, cmd, private=True), '')
        self.assertNotIn('send_file', self.names())
        self.say(CREATOR, 'بکاپ', private=True); self.assertIn('send_file', self.names())

    def test_persisted(self):
        import sqlite3
        self.say(CREATOR, 'فیلتر بد'); main.db.flush()
        row = sqlite3.connect('groups.db').execute('SELECT v FROM kv WHERE k=?', (str(CHAT),)).fetchone()
        self.assertIn('بد', json.loads(row[0])['filterlist'])

    def test_every_listed_command_has_handler_and_runs(self):
        cells = {}
        def walk(f):
            for n, c in zip(f.__code__.co_freevars, f.__closure__ or ()):
                try: v = c.cell_contents
                except ValueError: continue
                if n not in cells:
                    cells[n] = v
                    if callable(v) and hasattr(v, '__closure__') and hasattr(v, '__code__'): walk(v)
        walk(self.c.handlers['NewMessage'])
        async def fun(*a, **k): return 'x'
        main.get_fun_api = fun
        class R:
            content = b'x'
            def json(self): return {'ok': 0, 'result': ['u'], 'Results': {}}
        main.requests.get = lambda *a, **k: R()
        import io, contextlib
        for table, reply in (('list_command_users', 0), ('list_command_users_reply', 1), ('list_command_fulladmins', 0),
                             ('list_command_fulladmins_reply', 1), ('list_command_gold', 0), ('list_command_gold_reply', 1),
                             ('list_command_owner', 0), ('list_command_owner_reply', 1)):
            for cmd in cells[table]:
                if table.startswith('list_command_users'): self.assertIn(cmd, main.Listkeys, cmd)
                with self.subTest(cmd=cmd, table=table):
                    self.g['state'], self.g['owner'] = True, 1 if 'owner' in table else CREATOR
                    self.g['silent_list'], self.g['black_list'] = {}, {}
                    self.g['full_admins'], self.g['admins'] = {'30': 'fa'}, {}
                    self.say(USER, 'پیام'); mid = self.mid
                    who = 30 if 'fulladmins' in table else 1
                    self.g['keys'] = '1' * 90
                    err = io.StringIO(); n = len(self.c.sent) + len(self.c.calls)
                    with contextlib.redirect_stderr(err): self.say(who, cmd, reply=mid if reply else None)
                    self.assertEqual(err.getvalue(), '')
                    self.assertGreater(len(self.c.sent) + len(self.c.calls), n)


if __name__ == '__main__':
    unittest.main()
