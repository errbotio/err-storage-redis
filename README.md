err-storage-redis
=================

*This is a storage plugin for [Errbot](https://errbot.io/)
that uses Redis as persistent storage.*


Installation
------------

### Using `pip` (entry point package)

```bash
pip install git+https://github.com/errbotio/err-storage-redis.git
```

Errbot will automatically discover the storage plugin via the `errbot.backend_plugins` entry point.

### Using `BOT_EXTRA_STORAGE_PLUGINS_DIR`

Clone this repository, install the runtime dependencies, and point Errbot at the cloned directory:

```bash
git clone https://github.com/errbotio/err-storage-redis.git
pip install -r err-storage-redis/requirements.txt
```

Then set `BOT_EXTRA_STORAGE_PLUGINS_DIR` in your `config.py`:

```python
BOT_EXTRA_STORAGE_PLUGINS_DIR = "/path/to/err-storage-redis"
```


Configuration & Usage
---------------------

Configure Errbot to use the Redis storage plugin in your `config.py`:

```python
STORAGE = "Redis"
STORAGE_CONFIG = {
    "host": "localhost",
    "port": 6379,
    "db": 0,
    "password": "xyz123",
}
```

Any options in `STORAGE_CONFIG` are passed directly as keyword arguments to `redis.Redis`.

Start your bot in text mode to verify the configuration:

```bash
errbot -T
```


Testing & Development
---------------------

Requires Python 3.12 or newer. Tests use `fakeredis` and do not require a running Redis server.

1. Create a virtual environment and install the plugin with development dependencies:

   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   pip install ".[dev]"
   ```

2. Run the test suite:

   ```bash
   pytest -v
   ```

3. Run linting, import sorting, and formatting checks (or install the git pre-commit hook):

   ```bash
   ruff check .
   ruff format --check .
   ```

   To run checks automatically before every commit:

   ```bash
   pre-commit install
   pre-commit run --all-files
   ```
