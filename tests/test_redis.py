import importlib.metadata
import logging
from pathlib import Path
from unittest.mock import MagicMock

import fakeredis
import pytest
from errbot.backend_plugin_manager import BackendPluginManager
from errbot.bootstrap import CORE_STORAGE
from errbot.storage import StoreMixin
from errbot.storage.base import StoragePluginBase
from errbot.utils import entry_point_plugins, find_roots

from err_storage_redis import redisstorage
from err_storage_redis.redisstorage import RedisPlugin, RedisStorage, compat_str


class MockBotConfig:
    def __init__(self, storage_config=None):
        self.STORAGE_CONFIG = storage_config if storage_config is not None else {}
        self.BOT_LOG_LEVEL = logging.WARNING


class TestPackaging:
    def test_entry_point_registered(self):
        eps = importlib.metadata.entry_points(group="errbot.backend_plugins")
        names = [ep.name for ep in eps]
        assert "redis" in names

        ep = next(ep for ep in eps if ep.name == "redis")
        plugin_cls = ep.load()
        assert plugin_cls is RedisPlugin
        assert plugin_cls.__name__ == "RedisPlugin"

    def test_entry_point_discovers_plug_file(self):
        paths = entry_point_plugins("errbot.backend_plugins")
        plug_files = [Path(p) / "redisstorage.plug" for p in paths if (Path(p) / "redisstorage.plug").exists()]
        assert plug_files, "Expected redisstorage.plug to be discoverable via errbot.backend_plugins entry point"

    def test_repo_root_discovers_plug_file(self):
        repo_root = Path(__file__).resolve().parent.parent
        roots = find_roots(str(repo_root))
        expected = str(repo_root / "src" / "err_storage_redis")
        assert expected in roots

    def test_backend_plugin_manager_loads_via_entry_point(self):
        config = MockBotConfig({"host": "localhost", "port": 6379})
        bpm = BackendPluginManager(config, "errbot.storage", "Redis", StoragePluginBase, CORE_STORAGE)
        plugin = bpm.load_plugin()
        assert isinstance(plugin, StoragePluginBase)
        assert plugin.__class__.__name__ == "RedisPlugin"


class TestHelpers:
    @pytest.mark.parametrize(
        ("value", "expected"),
        [
            ("hello", "hello"),
            (b"hello", "hello"),
            ("héllo".encode("utf-8"), "héllo"),
            (123, "123"),
        ],
    )
    def test_compat_str(self, value, expected):
        assert compat_str(value) == expected


class TestRedisStorage:
    def test_storage_operations(self, monkeypatch):
        server = fakeredis.FakeServer()
        monkeypatch.setattr(redisstorage.redis, "Redis", lambda **kwargs: fakeredis.FakeRedis(server=server, **kwargs))

        config = MockBotConfig()
        plugin = RedisPlugin(config)
        storage = plugin.open("test_namespace")

        # Initial state
        assert storage.len() == 0
        assert list(storage.keys()) == []

        # Get non-existent
        with pytest.raises(KeyError):
            storage.get("key1")

        # Set and get basic values
        storage.set("key1", "value1")
        assert storage.len() == 1
        assert storage.get("key1") == "value1"
        assert list(storage.keys()) == ["key1"]

        # Set and get complex objects (list, dict, int)
        storage.set("key2", {"a": 1, "b": [2, 3]})
        assert storage.len() == 2
        assert storage.get("key2") == {"a": 1, "b": [2, 3]}
        assert set(storage.keys()) == {"key1", "key2"}

        # Keys containing colons or the namespace prefix
        storage.set("nested:errbot:test_namespace:key", "nested_val")
        assert storage.get("nested:errbot:test_namespace:key") == "nested_val"
        assert "nested:errbot:test_namespace:key" in storage.keys()

        # Overwrite value
        storage.set("key1", "new_value1")
        assert storage.get("key1") == "new_value1"

        # Remove non-existent key
        with pytest.raises(KeyError):
            storage.remove("nonexistent")

        # Remove existing keys
        storage.remove("key1")
        storage.remove("nested:errbot:test_namespace:key")
        assert storage.len() == 1
        with pytest.raises(KeyError):
            storage.get("key1")

        assert list(storage.keys()) == ["key2"]

        # Close storage
        storage.close()

    def test_decode_responses_true(self, monkeypatch):
        server = fakeredis.FakeServer()
        monkeypatch.setattr(redisstorage.redis, "Redis", lambda **kwargs: fakeredis.FakeRedis(server=server, **kwargs))

        config = MockBotConfig({"decode_responses": True})
        plugin = RedisPlugin(config)
        storage = plugin.open("decoded_ns")

        storage.set("greeting", {"msg": "hello"})
        assert storage.get("greeting") == {"msg": "hello"}
        assert storage.keys() == ["greeting"]
        storage.close()

    def test_storage_config_passed_to_redis_client(self, monkeypatch):
        captured = {}

        def fake_redis_factory(**kwargs):
            captured.update(kwargs)
            return fakeredis.FakeRedis()

        monkeypatch.setattr(redisstorage.redis, "Redis", fake_redis_factory)

        storage_cfg = {"host": "redis.internal", "port": 6380, "db": 2, "password": "secret"}
        plugin = RedisPlugin(MockBotConfig(storage_cfg))
        storage = plugin.open("cfg_ns")

        assert captured == storage_cfg
        storage.close()

    def test_multiple_namespaces(self, monkeypatch):
        server = fakeredis.FakeServer()
        monkeypatch.setattr(redisstorage.redis, "Redis", lambda **kwargs: fakeredis.FakeRedis(server=server, **kwargs))

        config = MockBotConfig()
        plugin = RedisPlugin(config)

        storage_a = plugin.open("namespace_a")
        storage_b = plugin.open("namespace_b")

        storage_a.set("shared_key", "value_a")
        storage_b.set("shared_key", "value_b")

        assert storage_a.get("shared_key") == "value_a"
        assert storage_b.get("shared_key") == "value_b"

        assert storage_a.len() == 1
        assert storage_b.len() == 1

        storage_a.close()
        storage_b.close()

    def test_simple_store_retrieve(self, monkeypatch):
        server = fakeredis.FakeServer()
        monkeypatch.setattr(redisstorage.redis, "Redis", lambda **kwargs: fakeredis.FakeRedis(server=server, **kwargs))

        config = MockBotConfig()
        plugin = RedisPlugin(config)
        sm = StoreMixin()
        sm.open_storage(plugin, "ns")
        sm["toto"] = "titui"
        assert "toto" in sm
        assert len(sm) == 1
        assert sm["toto"] == "titui"
        del sm["toto"]
        assert "toto" not in sm
        sm.close_storage()

    def test_mutable(self, monkeypatch):
        server = fakeredis.FakeServer()
        monkeypatch.setattr(redisstorage.redis, "Redis", lambda **kwargs: fakeredis.FakeRedis(server=server, **kwargs))

        config = MockBotConfig()
        plugin = RedisPlugin(config)
        sm = StoreMixin()
        sm.open_storage(plugin, "ns")
        sm["toto"] = [1, 3]

        with sm.mutable("toto") as titi:
            titi[1] = 5

        assert sm["toto"] == [1, 5]

        with sm.mutable("new_dict", {}) as data:
            data["count"] = 42

        assert sm["new_dict"] == {"count": 42}
        sm.close_storage()

    def test_close_closes_redis_client(self):
        mock_client = MagicMock()
        storage = RedisStorage(mock_client, "close_ns")
        storage.close()
        mock_client.close.assert_called_once()
