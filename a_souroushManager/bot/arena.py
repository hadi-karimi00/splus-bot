"""Free cross-group arena. One SQLite transaction per command."""
import random
import sqlite3
import time

GEAR = {'سلاح':'weapon','زره':'armor','سرعت':'speed'}
PRICES = [30,65,110,175,260]
ROLES = {'تیرانداز':'۳ آسیب بیشتر','کاوشگر':'۶ آسیب بیشتر در دانجن','نگهبان':'۳ آسیب کمتر از حریف'}
ITEMS = {'معجون':('potion',12),'سپر':('ward',18),'تقویت':('boost',15)}
ACTIONS = {f'{a} {i}':(a,i) for a in ('خرید','مصرف','ساخت','هدیه') for i in ITEMS}
UP = {f'{a} {i}':i for i in GEAR for a in ('ارتقا','ارتقاء','ارتقای')}
TARGET = {'پیو','پیو او','شلیک','امتیاز','پوینت بده','امتیاز بده'} | {f'هدیه {i}' for i in ITEMS}
TOP = {'برترین های پیو','پیو برتر','رتبه پیو'}
COMMANDS = TARGET | TOP | set(ACTIONS) | set(UP) | {'نقش '+r for r in ROLES} | {
    'پیو من','پیومن','پوینت من','پوینتم','احیا','پیو روشن','پیو خاموش','راهنما پیو','راهنما بازی',
    'تجهیزات','تجهیزات من','ارتقا تجهیزات','کوله','کوله پشتی','نقش پیو','نقش ها','فروشگاه پیو',
    'جایزه روزانه','ماموریت پیو','ماموریت روزانه','دانجن','حمله','حمله به دانجن'}
HELP = """⚔️ پیو • رایگان در همه گروه‌ها
پیو من • برترین‌های پیو • جایزه روزانه • ماموریت روزانه
روی پیام بازیکن دیگر بنویس پیو، شلیک یا امتیاز بده
دانجن • حمله • نقش پیو • تجهیزات • ارتقا سلاح، زره یا سرعت
کوله • فروشگاه پیو • خرید معجون • ساخت سپر • مصرف تقویت • هدیه معجون
پیو خاموش برای خروج • پیو روشن برای بازگشت
احیا پس از ۱۰ تا ۱۵ دقیقه با ۵ پوینت و یک دقیقه محافظ تا حمله بعدی"""


class Arena:
    def __init__(self,path='arena.db'):
        self.path = path
        self.sql = sqlite3.connect(path)
        self.sql.row_factory = sqlite3.Row
        self.sql.executescript("""
        CREATE TABLE IF NOT EXISTS players(
            id INTEGER PRIMARY KEY, uid INTEGER UNIQUE NOT NULL, points INTEGER DEFAULT 0,
            hp INTEGER DEFAULT 100, revive INTEGER DEFAULT 0, ready INTEGER DEFAULT 0,
            wins INTEGER DEFAULT 0, losses INTEGER DEFAULT 0, bosses INTEGER DEFAULT 0,
            gifts INTEGER DEFAULT 0, gave TEXT, daily TEXT, active INTEGER DEFAULT 1);
        CREATE INDEX IF NOT EXISTS ranking ON players(points DESC,id);
        CREATE INDEX IF NOT EXISTS fallen ON players(revive) WHERE hp=0;
        CREATE TABLE IF NOT EXISTS encounters(chat INTEGER PRIMARY KEY,name TEXT DEFAULT '',
            hp INTEGER DEFAULT 0, expires INTEGER DEFAULT 0, due INTEGER,last_play INTEGER);
        CREATE TABLE IF NOT EXISTS helpers(chat INTEGER,uid INTEGER,PRIMARY KEY(chat,uid));
        CREATE TABLE IF NOT EXISTS played(chat INTEGER,mid INTEGER,stamp INTEGER,PRIMARY KEY(chat,mid));
        CREATE INDEX IF NOT EXISTS played_stamp ON played(stamp);
        """)
        fields = {r['name'] for r in self.sql.execute('PRAGMA table_info(players)')}
        with self.sql:
            for field in 'weapon armor speed spent shield returns hits role_until potion ward boost ward_on boost_on shards role mission_day'.split():
                if field not in fields:
                    kind = 'TEXT' if field in ('role','mission_day') else 'INTEGER NOT NULL DEFAULT 0'
                    self.sql.execute(f'ALTER TABLE players ADD COLUMN {field} {kind}')

    def recover(self,now):
        self.sql.execute('''UPDATE players SET hp=100,shield=revive+60,revive=0,
            points=points+5,returns=returns+1 WHERE hp=0 AND revive<=?''',(now,))

    def player(self,uid):
        return self.sql.execute('SELECT * FROM players WHERE uid=?',(uid,)).fetchone()

    def profile(self,p,now):
        rank = 1+self.sql.execute('SELECT count(*) FROM players WHERE active=1 AND points>?',(p['points'],)).fetchone()[0]
        state = f"احیا در {p['revive']-now} ثانیه" if not p['hp'] else '🟩'*((p['hp']+9)//10)
        if p['shield']>now:state += f" محافظ {p['shield']-now} ثانیه"
        return (f"⚔️ پیو #{p['id']} • سطح {1+p['points']//100} • {p['role'] or 'بدون نقش'}\n"
                f"❤️ {p['hp']}/100 {state}\n⭐ {p['points']} پوینت • رتبه جهانی {rank}\n"
                f"قابل خرج {p['points']-p['spent']} • پاداش احیا {5*p['returns']}\n"
                f"سلاح {p['weapon']} • زره {p['armor']} • سرعت {p['speed']}\n"
                f"کیل {p['wins']} • شکست {p['losses']} • دانجن {p['bosses']} • هدیه {p['gifts']}\n"
                f"حمله بعدی {max(0,p['ready']-now,p['revive']-now)} ثانیه • راهنما پیو")

    def due(self,now):
        with self.sql:
            self.recover(now)
            self.sql.execute('DELETE FROM played WHERE stamp<?',(now-86400,))
        return [r[0] for r in self.sql.execute('SELECT chat FROM encounters WHERE due<=? AND last_play>?',(now,now-1800))]

    def boss(self,chat):
        return self.sql.execute('SELECT * FROM encounters WHERE chat=?',(chat,)).fetchone()

    def spawn(self,chat,now):
        name = random.choice(['اژدهای مه','نگهبان یخی','غول سنگی','مار سایه‌ها','شوالیه آتش'])
        self.sql.execute('DELETE FROM helpers WHERE chat=?',(chat,))
        self.sql.execute('UPDATE encounters SET name=?,hp=160,expires=?,due=? WHERE chat=?',
                         (name,now+900,now+random.randint(3600,7200),chat))
        return f'🐲 دانجن {name} • ۱۶۰ جان • ۱۵ دقیقه فرصت\nبرای مبارزه بنویس «حمله»'

    def play(self,chat,mid,uid,cmd,target=None,now=None):
        now = int(time.time()) if now is None else now
        day = time.strftime('%Y%m%d',time.localtime(now))
        if cmd not in COMMANDS or not mid or uid<=0:return
        with self.sql:
            if not self.sql.execute('INSERT OR IGNORE INTO played VALUES(?,?,?)',(chat,mid,now)).rowcount:return
            self.recover(now)
            if cmd.startswith('راهنما'):return HELP
            if cmd in TOP:
                rows = self.sql.execute('SELECT id,points FROM players WHERE active=1 ORDER BY points DESC,id LIMIT 10')
                return '🏆 برترین‌های پیو\n'+'\n'.join(f"{i}. بازیکن #{p['id']} • {p['points']} پوینت" for i,p in enumerate(rows,1))
            self.sql.execute('INSERT OR IGNORE INTO players(uid) VALUES(?)',(uid,))
            if cmd in ('پیو خاموش','پیو روشن'):
                self.sql.execute('UPDATE players SET active=? WHERE uid=?',(cmd=='پیو روشن',uid))
                return cmd+' شد. امتیازها محفوظ است.'
            p = self.player(uid)
            if not p['active']:return 'برای بازگشت بنویس «پیو روشن».'
            self.sql.execute('''INSERT INTO encounters(chat,due,last_play) VALUES(?,?,?)
                ON CONFLICT(chat) DO UPDATE SET last_play=excluded.last_play''',(chat,now,now))
            if cmd in ('پیو من','پیومن','پوینت من','پوینتم','احیا') or (cmd=='پیو' and not target):
                return self.profile(p,now)
            if cmd=='جایزه روزانه':
                if p['daily']==day:return 'فردا دوباره برگرد!'
                self.sql.execute('UPDATE players SET daily=?,points=points+15 WHERE uid=?',(day,uid))
                return '۱۵ پوینت گرفتی!'
            if cmd in TARGET:
                if not target or target<=0 or uid==target:return 'روی پیام بازیکن دیگر ریپلای کن.'
                victim = self.player(target)
                if not victim or not victim['active']:return 'این کاربر در بازی نیست. برای ورود «پیو من» بفرستد.'
                if cmd in ('پیو','پیو او'):return self.profile(victim,now)
                if cmd=='شلیک':
                    if not victim['hp']:return 'حریف در حال احیاست.'
                    if victim['shield']>now:return 'حریف محافظ دارد.'
                    return self.fight(chat,p,victim,now,day)
                if cmd not in ACTIONS:
                    if p['gave']==day:return 'هر روز یک هدیه داری. فردا برگرد.'
                    self.sql.execute('UPDATE players SET gave=? WHERE uid=?',(day,uid))
                    self.sql.execute('UPDATE players SET points=points+5,gifts=gifts+1 WHERE uid=?',(target,))
                    return '۵ پوینت هدیه رسید.'
            if cmd in ('دانجن','حمله','حمله به دانجن'):
                b = self.boss(chat)
                if cmd=='دانجن':
                    if b['due']<=now:return self.spawn(chat,now)
                    if b['hp'] and b['expires']>now:return f"🐲 {b['name']} • {b['hp']}/160 جان • {b['expires']-now} ثانیه"
                    return f"دانجن بعدی تا {(b['due']-now+59)//60} دقیقه دیگر"
                if not b['hp'] or b['expires']<=now:return 'دشمن فعالی نیست. بنویس «دانجن».'
                return self.fight(chat,p,None,now,day)
            return self.shop(p,cmd,target,day,now)

    def fight(self,chat,p,v,now,day):
        if not p['hp']:return f"تا احیا {p['revive']-now} ثانیه مانده."
        if now<p['ready']:return f"{p['ready']-now} ثانیه تا حمله بعدی"
        uid = p['uid']
        hit = random.randint(18,32)+2*p['weapon']+8*p['boost_on']
        shards = 0
        extra = ''
        if v:
            hit += 3*(p['role']=='تیرانداز')-2*v['armor']-3*(v['role']=='نگهبان')-12*v['ward_on']
            hit = min(v['hp'],max(1,hit))
            hp = v['hp']-hit
            delay = 0 if hp else random.randint(10,15)
            self.sql.execute('UPDATE players SET hp=?,ward_on=0,revive=?,losses=losses+? WHERE uid=?',
                             (hp,now+60*delay if delay else 0,int(not hp),v['uid']))
            reward = 3 if hp else 25
            name = f"بازیکن #{v['id']}"
            if delay:extra = f'\nکیل! احیا بعد از {delay} دقیقه با ۵ پوینت'
        else:
            b = self.boss(chat)
            name = b['name']
            hit = min(b['hp'],hit+6*(p['role']=='کاوشگر'))
            hp = b['hp']-hit
            reward,shards = (6,1) if hp else (40,3)
            self.sql.execute('UPDATE encounters SET hp=? WHERE chat=?',(hp,chat))
            if hp:
                self.sql.execute('INSERT OR IGNORE INTO helpers VALUES(?,?)',(chat,uid))
            else:
                n = self.sql.execute('UPDATE players SET points=points+10 WHERE uid!=? AND uid IN (SELECT uid FROM helpers WHERE chat=?)',(uid,chat)).rowcount
                self.sql.execute('DELETE FROM helpers WHERE chat=?',(chat,))
                extra = f'\nدشمن شکست خورد! پاداش همکاری برای {n} نفر، هر نفر ۱۰ پوینت'
            extra += f'\n{shards} قطعه گرفتی.'
        hits = p['hits'] if p['mission_day']==day else 0
        bonus = int(hits==4)
        self.sql.execute('''UPDATE players SET boost_on=0,shield=0,ready=?,points=points+?,wins=wins+?,
            bosses=bosses+?,mission_day=?,hits=?,potion=potion+?,shards=shards+? WHERE uid=?''',
            (now+30-2*p['speed'],reward+20*bonus,int(not hp and v is not None),int(not hp and v is None),
             day,min(5,hits+1),bonus,shards,uid))
        if bonus:extra += '\nماموریت کامل شد! ۲۰ پوینت و یک معجون'
        return f'🎯 {name} • {hit} آسیب • جان باقی‌مانده {hp} • +{reward} پوینت{extra}'

    def shop(self,p,cmd,target,day,now):
        uid = p['uid']
        balance = p['points']-p['spent']
        if cmd in ('نقش پیو','نقش ها'):
            return '\n'.join(f'نقش {r} • {e}' for r,e in ROLES.items())
        if cmd.startswith('نقش '):
            if now<p['role_until']:return f"تغییر بعدی تا {(p['role_until']-now+59)//60} دقیقه دیگر"
            self.sql.execute('UPDATE players SET role=?,role_until=? WHERE uid=?',(cmd[4:],now+86400,uid))
            return cmd+' انتخاب شد.'
        if cmd.startswith('ماموریت'):
            hits = p['hits'] if p['mission_day']==day else 0
            return f'ضربه موفق {hits}/5 • پاداش ۲۰ پوینت و یک معجون'
        if cmd in ('تجهیزات','تجهیزات من','ارتقا تجهیزات'):
            rows = [f'موجودی {balance} پوینت']
            for name,key in GEAR.items():
                level = p[key]
                cost = PRICES[level] if level<5 else 'کامل'
                rows.append(f'ارتقا {name} • سطح {level} • هزینه {cost}')
            return '\n'.join(rows)
        if cmd in UP:
            item = UP[cmd]
            key = GEAR[item]
            level = p[key]
            if level>=5:return 'بالاترین سطح'
            cost = PRICES[level]
            if cost>balance:return f'{cost-balance} پوینت کم داری.'
            self.sql.execute(f'UPDATE players SET {key}={key}+1,spent=spent+? WHERE uid=?',(cost,uid))
            return f'{item} سطح {level+1} • موجودی {balance-cost} پوینت'
        if cmd.startswith('کوله'):
            rows = [f"موجودی {balance} پوینت • {p['shards']} قطعه"]
            for name,(key,_) in ITEMS.items():
                active = key!='potion' and p[key+'_on']
                rows.append(f'{name} × {p[key]}'+(' فعال' if active else ''))
            return '\n'.join(rows)
        if cmd=='فروشگاه پیو':
            return 'خرید معجون • ۱۲ پوینت برای ۳۰ جان\nخرید سپر • ۱۸ پوینت برای ۱۲ دفاع\nخرید تقویت • ۱۵ پوینت برای ۸ آسیب بیشتر\nساخت هر آیتم با سه قطعه'
        verb,item = ACTIONS[cmd]
        key,cost = ITEMS[item]
        if verb=='خرید':
            if cost>balance:return 'موجودی کافی نیست.'
            self.sql.execute(f'UPDATE players SET {key}={key}+1,spent=spent+? WHERE uid=?',(cost,uid))
            return item+' خریداری شد.'
        if verb=='ساخت':
            if p['shards']<3:return 'سه قطعه لازم داری.'
            self.sql.execute(f'UPDATE players SET {key}={key}+1,shards=shards-3 WHERE uid=?',(uid,))
            return item+' ساخته شد.'
        if not p[key]:return item+' نداری.'
        if verb=='هدیه':
            self.sql.execute(f'UPDATE players SET {key}={key}+1 WHERE uid=?',(target,))
            result = item+' منتقل شد.'
        elif not p['hp']:return 'تا احیا صبر کن.'
        elif key=='potion':
            if p['hp']==100:return 'جان کامل است.'
            hp = min(100,p['hp']+30)
            self.sql.execute('UPDATE players SET hp=? WHERE uid=?',(hp,uid))
            result = f'جان {hp}/100'
        else:
            if p[key+'_on']:return 'از قبل فعال است.'
            self.sql.execute(f'UPDATE players SET {key}_on=1 WHERE uid=?',(uid,))
            result = item+' فعال شد.'
        self.sql.execute(f'UPDATE players SET {key}={key}-1 WHERE uid=?',(uid,))
        return result


game = Arena()
