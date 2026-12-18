import logging
from typing import Any

import redis
from errbot.storage.base import StorageBase, StoragePluginBase
from jsonpickle import decode, encode

log = logging.getLogger("errbot.storage.redis")

GLOBAL_PREFIX = "errbot"


def compat_str(s: Any) -> str:
    """Return *s* as a ``str``, decoding UTF-8 ``bytes`` if necessary."""
    if isinstance(s, str):
        return s
    if isinstance(s, bytes):
        return s.decode("utf-8")
    return str(s)


class RedisStorage(StorageBase):
    def _make_nskey(self, key: str) -> str:
        return ":".join((GLOBAL_PREFIX, self.ns, compat_str(key)))

    def __init__(self, redis_client: redis.Redis, namespace: str) -> None:
        self.redis = redis_client
        self.ns = namespace
        self._all_keys = self._make_nskey("*")
        self.ns_prefix = self._make_nskey("")

    def get(self, key: str) -> Any:
        unique_key = self._make_nskey(key)
        log.debug("Get key: %s", unique_key)
        result = self.redis.get(unique_key)
        if result is None:
            raise KeyError(f"{unique_key} doesn't exist.")
        return decode(compat_str(result), keys=True)

    def remove(self, key: str) -> None:
        unique_key = self._make_nskey(key)
        log.debug("Removing value at '%s'", unique_key)
        result = self.redis.delete(unique_key)
        if not result:
            raise KeyError(f"{unique_key} does not exist")

    def set(self, key: str, value: Any) -> None:
        unique_key = self._make_nskey(key)
        encoded = encode(value, keys=True)
        log.debug("Setting value '%s' at '%s'", encoded, unique_key)
        self.redis.set(unique_key, encoded)

    def len(self) -> int:
        return len(self.keys())

    def keys(self) -> list[str]:
        filtered_keys = []
        for key in self.redis.scan_iter(match=self._all_keys):
            log.debug("Key (pre-filter): %s", key)
            key_str = compat_str(key)
            filtered_keys.append(key_str.removeprefix(self.ns_prefix))

        log.debug("Keys: %s", filtered_keys)
        return filtered_keys

    def close(self) -> None:
        self.redis.close()


class RedisPlugin(StoragePluginBase):
    def __init__(self, bot_config: Any) -> None:
        super().__init__(bot_config)

    def open(self, namespace: str) -> StorageBase:
        config = self._storage_config
        connection = redis.Redis(**config)
        return RedisStorage(connection, namespace)
