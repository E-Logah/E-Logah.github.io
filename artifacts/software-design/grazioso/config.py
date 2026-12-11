"""Application settings, read from environment variables.

Keeping credentials and connection details out of the source code means the
repository can be shared safely and each environment (laptop, Codio, a server)
can use its own values without editing any file.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Mapping, Optional


class ConfigError(Exception):
    """Raised when a required setting is missing or has an invalid value."""


_TRUE_VALUES = {"1", "true", "yes", "on"}
_FALSE_VALUES = {"0", "false", "no", "off", ""}


def _read_bool(env: Mapping[str, str], name: str, default: bool) -> bool:
    """Read a true/false setting such as AAC_TLS or AAC_DASH_DEBUG."""
    raw = env.get(name)
    if raw is None:
        return default
    value = raw.strip().lower()
    if value in _TRUE_VALUES:
        return True
    if value in _FALSE_VALUES:
        return False
    raise ConfigError(f"{name} must be true or false, not {raw!r}")


def _read_port(env: Mapping[str, str], name: str, default: int) -> int:
    """Read a TCP port number setting."""
    raw = env.get(name)
    if raw is None:
        return default
    try:
        port = int(raw)
    except ValueError:
        raise ConfigError(f"{name} must be a whole number, not {raw!r}") from None
    if not 1 <= port <= 65535:
        raise ConfigError(f"{name} must be between 1 and 65535, not {port}")
    return port


@dataclass(frozen=True)
class Settings:
    """All settings the application needs.

    The password is excluded from repr() so it cannot leak into log messages
    or error output by accident.
    """

    username: str
    password: str = field(repr=False)
    host: str = "localhost"
    port: int = 27017
    auth_source: str = "admin"
    database: str = "aac"
    collection: str = "animals"
    tls: bool = False
    dash_host: str = "127.0.0.1"
    dash_port: int = 8050
    dash_debug: bool = False

    @classmethod
    def from_env(cls, env: Optional[Mapping[str, str]] = None) -> "Settings":
        """Build settings from environment variables.

        Required: AAC_USER, AAC_PASSWORD.
        Optional: AAC_HOST, AAC_PORT, AAC_AUTH_SOURCE, AAC_DATABASE,
        AAC_COLLECTION, AAC_TLS, AAC_DASH_HOST, AAC_DASH_PORT, AAC_DASH_DEBUG.
        """
        env = os.environ if env is None else env

        missing = [name for name in ("AAC_USER", "AAC_PASSWORD") if not env.get(name)]
        if missing:
            raise ConfigError(
                "Missing required environment variable(s): " + ", ".join(missing)
            )

        return cls(
            username=env["AAC_USER"],
            password=env["AAC_PASSWORD"],
            host=env.get("AAC_HOST", "localhost"),
            port=_read_port(env, "AAC_PORT", 27017),
            auth_source=env.get("AAC_AUTH_SOURCE", "admin"),
            database=env.get("AAC_DATABASE", "aac"),
            collection=env.get("AAC_COLLECTION", "animals"),
            tls=_read_bool(env, "AAC_TLS", False),
            dash_host=env.get("AAC_DASH_HOST", "127.0.0.1"),
            dash_port=_read_port(env, "AAC_DASH_PORT", 8050),
            dash_debug=_read_bool(env, "AAC_DASH_DEBUG", False),
        )
