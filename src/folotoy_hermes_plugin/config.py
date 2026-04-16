"""FoloToy plugin configuration.

Configuration is sourced from environment variables (or the hermes
PlatformConfig.extra dict passed to the adapter). Two auth flows are
supported; direct SN+Key is the default.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Optional


DEFAULT_API_URL = "https://api.folotoy.cn"
DEFAULT_MQTT_HOST = os.getenv("FOLOTOY_MQTT_HOST", "f.folotoy.cn")
DEFAULT_MQTT_PORT = 1883

DEFAULT_SUMMARY_ENABLED = True
DEFAULT_SUMMARY_MAX_CHARS = 200

DEFAULT_SENTENCE_SPLIT_ENABLED = True
DEFAULT_SENTENCE_SPLIT_DELIMITERS = "！。？；!.?;~"

DEFAULT_SOOTHING_LOOP_ENABLED = True
DEFAULT_SOOTHING_LOOP_INTERVAL_MS = 3000
DEFAULT_SOOTHING_LOOP_MAX_COUNT = 3


@dataclass
class FolotoyConfig:
    """Flat config parsed from env vars or PlatformConfig.extra."""

    # auth
    flow: str = "direct"  # "direct" | "api"
    toy_sn: str = ""
    toy_key: str = ""
    api_url: str = DEFAULT_API_URL
    api_key: str = ""

    # mqtt
    mqtt_host: str = DEFAULT_MQTT_HOST
    mqtt_port: int = DEFAULT_MQTT_PORT

    # behaviour
    sentence_split_enabled: bool = DEFAULT_SENTENCE_SPLIT_ENABLED
    sentence_split_delimiters: str = DEFAULT_SENTENCE_SPLIT_DELIMITERS
    soothing_loop_enabled: bool = DEFAULT_SOOTHING_LOOP_ENABLED
    soothing_loop_interval_ms: int = DEFAULT_SOOTHING_LOOP_INTERVAL_MS
    soothing_loop_max_count: int = DEFAULT_SOOTHING_LOOP_MAX_COUNT

    @classmethod
    def from_env(cls, extra: Optional[dict] = None) -> "FolotoyConfig":
        extra = extra or {}

        def pick(name: str, env: str, default):
            if name in extra and extra[name] not in (None, ""):
                return extra[name]
            val = os.getenv(env)
            if val not in (None, ""):
                return val
            return default

        cfg = cls(
            flow=str(pick("flow", "FOLOTOY_FLOW", "direct")),
            toy_sn=str(pick("toy_sn", "FOLOTOY_TOY_SN", "")),
            toy_key=str(pick("toy_key", "FOLOTOY_TOY_KEY", "")),
            api_url=str(pick("api_url", "FOLOTOY_API_URL", DEFAULT_API_URL)),
            api_key=str(pick("api_key", "FOLOTOY_API_KEY", "")),
            mqtt_host=str(pick("mqtt_host", "FOLOTOY_MQTT_HOST", DEFAULT_MQTT_HOST)),
            mqtt_port=int(pick("mqtt_port", "FOLOTOY_MQTT_PORT", DEFAULT_MQTT_PORT)),
            sentence_split_enabled=_as_bool(
                pick("sentence_split_enabled", "FOLOTOY_SENTENCE_SPLIT_ENABLED",
                     DEFAULT_SENTENCE_SPLIT_ENABLED)
            ),
            sentence_split_delimiters=str(
                pick("sentence_split_delimiters", "FOLOTOY_SENTENCE_SPLIT_DELIMITERS",
                     DEFAULT_SENTENCE_SPLIT_DELIMITERS)
            ),
            soothing_loop_enabled=_as_bool(
                pick("soothing_loop_enabled", "FOLOTOY_SOOTHING_LOOP_ENABLED",
                     DEFAULT_SOOTHING_LOOP_ENABLED)
            ),
            soothing_loop_interval_ms=int(
                pick("soothing_loop_interval_ms", "FOLOTOY_SOOTHING_LOOP_INTERVAL_MS",
                     DEFAULT_SOOTHING_LOOP_INTERVAL_MS)
            ),
            soothing_loop_max_count=int(
                pick("soothing_loop_max_count", "FOLOTOY_SOOTHING_LOOP_MAX_COUNT",
                     DEFAULT_SOOTHING_LOOP_MAX_COUNT)
            ),
        )
        return cfg


def _as_bool(v) -> bool:
    if isinstance(v, bool):
        return v
    return str(v).strip().lower() in ("1", "true", "yes", "on")
