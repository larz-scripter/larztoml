"""larztoml — TOML read and write. Pure Python (back to 3.8), zero dependencies.

The stdlib gained tomllib in 3.11, but it only reads and only on new Pythons.
larztoml both parses and serializes TOML on any supported Python, no dependency.

    from larztoml import loads, dumps
    cfg = loads('title = "app"\\n[server]\\nport = 8080')
    dumps(cfg)

Part of the Larz stack — https://github.com/larz-scripter/larztoml
"""

from .toml import TOMLError, dumps, loads

__version__ = "0.1.0"
__all__ = ["loads", "dumps", "TOMLError", "__version__"]
