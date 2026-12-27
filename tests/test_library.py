"""python -m unittest discover tests"""
import asyncio, logging, os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'splusthon'))
from types import SimpleNamespace
from aiohttp import web
from splusthon import utils
from splusthon.client.users import UserMethods
from splusthon.tl import types
from splusthon.network.connection.websocket import ConnectionWebSocket


class Loggers(dict):
    def __missing__(self, key):
        return logging.getLogger(key)


class WebSocketReset(unittest.IsolatedAsyncioTestCase):
    async def test_periodic_reset_is_reported_and_reconnectable(self):
        async def ws(request):
            s = web.WebSocketResponse(protocols=['binary'])
            await s.prepare(request)
            async for _ in s:
                pass
            return s
        app = web.Application()
        app.router.add_get('/apiws', ws)
        runner = web.AppRunner(app)
        await runner.setup()
        site = web.TCPSite(runner, '127.0.0.1', 0)
        await site.start()
        port = site._server.sockets[0].getsockname()[1]

        conn = ConnectionWebSocket('127.0.0.1', port, 1, loggers=Loggers())
        conn._reconnect_interval = 0.2
        await conn.connect(timeout=5)
        try:
            # The sender only reconnects when recv() raises; silence means a dead bot.
            with self.assertRaises(ConnectionError):
                await asyncio.wait_for(conn.recv(), 2)
            await conn.disconnect()
            await conn.connect(timeout=5)
            self.assertTrue(conn._connected)
        finally:
            await conn.disconnect()
            await conn._session.close()
            await runner.cleanup()


class EntityWithoutGetChannels(unittest.IsolatedAsyncioTestCase):
    async def test_falls_back_to_full_channel(self):
        chan = types.Channel(id=7, title='g', photo=types.ChatPhotoEmpty(), date=None, access_hash=5)

        class Client(UserMethods):
            async def __call__(self, req):
                empty = type(req).__name__ == 'GetChannelsRequest'
                return SimpleNamespace(chats=[] if empty else [chan])
        self.assertIs(await Client().get_entity(types.InputPeerChannel(7, 5)), chan)


class ParseUsername(unittest.TestCase):
    def test_splus_links(self):
        for link, want in {
            'https://splus.ir/joinchat/AbC': ('AbC', True),
            'https://splus.ir/+AbC': ('AbC', True),
            'https://splus.ir/Arno': ('arno', False),
            'https://web.splus.ir/arno': ('arno', False),
            '@arno': ('arno', False),
            'https://t.me/joinchat/xx': ('xx', True),
        }.items():
            self.assertEqual(utils.parse_username(link), want, link)


if __name__ == '__main__':
    unittest.main()
