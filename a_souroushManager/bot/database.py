import os
import json
import sqlite3
import threading
from typing import Any, Optional

def _smart_key(key) -> str:
    return str(key)

class _SmartKeyView:

    def __init__(self, cache: dict):
        self._cache = cache

    def __contains__(self, key) -> bool:
        return key in self._cache or str(key) in self._cache

    def __iter__(self):
        return iter(self._cache)

    def __len__(self) -> int:
        return len(self._cache)

    def __repr__(self):
        return repr(list(self._cache.keys()))


class _SmartItemsView:
    def __init__(self, cache: dict):
        self._cache = cache

    def __iter__(self):
        return iter(self._cache.items())

    def __len__(self) -> int:
        return len(self._cache)


class _SmartValuesView:
    def __init__(self, cache: dict):
        self._cache = cache

    def __iter__(self):
        return iter(self._cache.values())

    def __len__(self) -> int:
        return len(self._cache)


class _SmartView:

    def __init__(self, cache: dict):
        self._cache = cache

    def _resolve(self, key):
        if key in self._cache:
            return key
        s = str(key)
        if s in self._cache:
            return s
        return key

    def __contains__(self, key) -> bool:
        return key in self._cache or str(key) in self._cache

    def __getitem__(self, key):
        return self._cache[self._resolve(key)]

    def get(self, key, default=None):
        if key in self._cache:
            return self._cache[key]
        s = str(key)
        if s in self._cache:
            return self._cache[s]
        return default

    def keys(self):
        return _SmartKeyView(self._cache)

    def items(self):
        return _SmartItemsView(self._cache)

    def values(self):
        return _SmartValuesView(self._cache)

    def __iter__(self):
        return iter(self._cache)

    def __len__(self) -> int:
        return len(self._cache)

    def __repr__(self):
        return repr(self._cache)


class Store:

    def __init__(self, path: str, flush_interval: float = 2.0):
        self.path = path
        self.flush_interval = flush_interval
        self._cache: dict = {}
        self._dirty: bool = False
        self._lock = threading.Lock()
        self._running: bool = True
        self._flush_thread: Optional[threading.Thread] = None
        self._load()
        self._start_auto_flush()
        import atexit
        atexit.register(self.stop)

    def _load(self):
        db_dir = os.path.dirname(self.path)
        if db_dir:
            os.makedirs(db_dir, exist_ok=True)
        conn = sqlite3.connect(self.path)
        try:
            conn.execute('CREATE TABLE IF NOT EXISTS kv (k TEXT PRIMARY KEY, v TEXT NOT NULL)')
            rows = conn.execute('SELECT k, v FROM kv').fetchall()
        finally:
            conn.close()
        if rows:
            self._cache = {k:json.loads(v) for k,v in rows}
            return
        self._cache = {}
        legacy = self.path[:-3] + '.json' if self.path.endswith('.db') else None
        if legacy and os.path.exists(legacy):
            try:
                with open(legacy, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                if isinstance(data, dict):
                    self._cache = data
            except Exception:
                self._cache = {}
        self._write_to_disk()

    def _write_to_disk(self):
        conn = sqlite3.connect(self.path)
        try:
            with conn:
                conn.execute('CREATE TABLE IF NOT EXISTS kv (k TEXT PRIMARY KEY, v TEXT NOT NULL)')
                conn.execute('DELETE FROM kv')
                conn.executemany('INSERT INTO kv (k, v) VALUES (?, ?)', [(str(k),json.dumps(v,ensure_ascii=False)) for k,v in self._cache.items()])
        finally:
            conn.close()

    def _start_auto_flush(self):
        self._flush_event = threading.Event()
        self._flush_thread = threading.Thread(target=self._auto_flush_loop, daemon=True)
        self._flush_thread.start()

    def _auto_flush_loop(self):
        while self._running:
            try:self.flush()
            except Exception:pass  # _dirty روشن مانده و نوبت بعد دوباره نوشته می‌شود
            self._flush_event.wait(timeout=self.flush_interval)
            self._flush_event.clear()

    def flush(self):
        with self._lock:
            if self._dirty:
                # قبل از نوشتن خاموش می‌شود تا تغییرات همزمان با نوشتن گم نشوند
                self._dirty = False
                try:self._write_to_disk()
                except BaseException:
                    self._dirty = True
                    raise

    def stop(self):
        self._running = False
        self._flush_event.set()
        self.flush()

    def read(self) -> _SmartView:
        return _SmartView(self._cache)

    @staticmethod
    def _normalize_key(key) -> str:
        return str(key)

    @staticmethod
    def _split_key(key) -> list:
        if isinstance(key, int):
            return [str(key)]
        return str(key).split('.')

    def get(self, key, default: Any = None) -> Any:
        keys = self._split_key(key)
        value = self._cache
        for k in keys:
            k_str = str(k)
            if isinstance(value, dict) and k_str in value:
                value = value[k_str]
            else:
                return default
        return value

    def set(self, key, value: Any):
        keys = self._split_key(key)
        current = self._cache
        for k in keys[:-1]:
            k_str = str(k)
            if k_str not in current or not isinstance(current[k_str], dict):
                current[k_str] = {}
            current = current[k_str]
        current[str(keys[-1])] = value
        self._dirty = True

    def delete(self, key) -> bool:
        keys = self._split_key(key)
        current = self._cache
        for k in keys[:-1]:
            k_str = str(k)
            if k_str not in current or not isinstance(current[k_str], dict):
                return False
            current = current[k_str]
        last = str(keys[-1])
        if last in current:
            del current[last]
            self._dirty = True
            return True
        return False

    def write(self, data: dict):
        self._cache = data
        self._dirty = True

    def __getitem__(self, key) -> Any:
        return self._cache[str(key)]

    def __setitem__(self, key, value: Any):
        self._cache[str(key)] = value
        self._dirty = True

    def __delitem__(self, key):
        del self._cache[str(key)]
        self._dirty = True

    def __contains__(self, key) -> bool:
        return str(key) in self._cache

    def __iter__(self):
        return iter(self._cache)

    def keys(self):
        return _SmartKeyView(self._cache)

    def items(self):
        return _SmartItemsView(self._cache)

    def values(self):
        return _SmartValuesView(self._cache)

    def dump(self):
        print(json.dumps(self._cache, indent=2, ensure_ascii=False))

    def autosave(self) -> 'AutoSaveDict':
        ad = AutoSaveDict(self)
        for k, v in list(self._cache.items()):
            ad[k] = v 
        self._cache = ad
        return ad

    def info(self, chat_id) -> dict:
        data = self.get(chat_id)
        if data is None:
            return {}
        if isinstance(data, dict):
            return data
        return {'value': data}


def _wrap(store, value):
    if isinstance(value, dict):
        ad = value if isinstance(value, AutoSaveDict) else AutoSaveDict(store)
        for k, v in list(value.items()):
            dict.__setitem__(ad, k, _wrap(store, v))
        return ad
    if isinstance(value, list):
        if isinstance(value, AutoSaveList):
            for i, v in enumerate(value):
                list.__setitem__(value, i, _wrap(store, v))
            return value
        al = AutoSaveList(store)
        for v in value:
            list.append(al, _wrap(store, v))
        return al
    return value


class AutoSaveDict(dict):
    __slots__ = ('_store',)

    def __init__(self, store=None, *args, **kwargs):
        super().__init__(*args, **kwargs)
        object.__setattr__(self, '_store', store)

    def _mark_dirty(self):
        store = object.__getattribute__(self, '_store')
        if store is not None:
            store._dirty = True

    def _wrap(self, value):
        return _wrap(object.__getattribute__(self, '_store'), value)

    def __setitem__(self, key, value):
        super().__setitem__(key, self._wrap(value))
        self._mark_dirty()

    def __delitem__(self, key):
        super().__delitem__(key)
        self._mark_dirty()

    def update(self, *args, **kwargs):
        other = dict(*args, **kwargs)
        for k, v in other.items():
            super().__setitem__(k, self._wrap(v))
        self._mark_dirty()

    def setdefault(self, key, default=None):
        if key not in self:
            self[key] = default
        return self[key]

    def pop(self, key, *args):
        had = key in self
        result = super().pop(key, *args)
        if had:
            self._mark_dirty()
        return result

    def popitem(self):
        result = super().popitem()
        self._mark_dirty()
        return result

    def clear(self):
        if len(self):
            super().clear()
            self._mark_dirty()


class AutoSaveList(list):
    __slots__ = ('_store',)

    def __init__(self, store=None, *args, **kwargs):
        super().__init__(*args, **kwargs)
        object.__setattr__(self, '_store', store)

    def _mark_dirty(self):
        store = object.__getattribute__(self, '_store')
        if store is not None:
            store._dirty = True

    def _wrap(self, value):
        return _wrap(object.__getattribute__(self, '_store'), value)

    def append(self, value):
        super().append(self._wrap(value))
        self._mark_dirty()

    def extend(self, values):
        for v in values:
            self.append(v)

    def insert(self, index, value):
        super().insert(index, self._wrap(value))
        self._mark_dirty()

    def remove(self, value):
        super().remove(value)
        self._mark_dirty()

    def pop(self, *args):
        result = super().pop(*args)
        self._mark_dirty()
        return result

    def clear(self):
        if len(self):
            super().clear()
            self._mark_dirty()

    def __setitem__(self, index, value):
        super().__setitem__(index, self._wrap(value))
        self._mark_dirty()

    def __delitem__(self, index):
        super().__delitem__(index)
        self._mark_dirty()

    def sort(self, *args, **kwargs):
        super().sort(*args, **kwargs)
        self._mark_dirty()

    def reverse(self):
        super().reverse()
        self._mark_dirty()


class Database:

    def __init__(self, flush_interval: float = 15.0):
        self.groups  = Store('groups.db',  flush_interval)
        self.users   = Store('users.db',   flush_interval)
        self.speak   = Store('speak.db',   flush_interval)
        self.blocked = Store('blocked.db', flush_interval)

    def flush(self):
        self.groups.flush()
        self.users.flush()
        self.speak.flush()
        self.blocked.flush()

    def stop(self):
        self.groups.stop()
        self.users.stop()
        self.speak.stop()
        self.blocked.stop()


db = Database()
