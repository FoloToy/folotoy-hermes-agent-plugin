"""MQTT credential resolution and topic helpers for FoloToy."""
from __future__ import annotations

from dataclasses import dataclass

from .config import FolotoyConfig


@dataclass
class MqttCredentials:
    username: str
    password: str
    toy_sn: str


def direct_credentials(cfg: FolotoyConfig) -> MqttCredentials:
    return MqttCredentials(username=cfg.toy_sn, password=cfg.toy_key, toy_sn=cfg.toy_sn)


async def fetch_credentials(cfg: FolotoyConfig) -> MqttCredentials:
    """Exchange an API key for MQTT credentials (Flow 1)."""
    import aiohttp  # lazy import — only needed for API flow

    url = f"{cfg.api_url.rstrip('/')}/v1/openapi/create_mqtt_token"
    headers = {
        "Authorization": f"Bearer {cfg.api_key}",
        "Content-Type": "application/json",
    }
    async with aiohttp.ClientSession() as sess:
        async with sess.post(url, json={"toy_sn": cfg.toy_sn}, headers=headers) as r:
            if r.status >= 400:
                body = await r.text()
                raise RuntimeError(f"FoloToy token fetch failed: {r.status} {body}")
            data = await r.json()
    return MqttCredentials(
        username=data["username"],
        password=data["password"],
        toy_sn=cfg.toy_sn,
    )


async def resolve_credentials(cfg: FolotoyConfig) -> MqttCredentials:
    if cfg.flow == "api":
        return await fetch_credentials(cfg)
    return direct_credentials(cfg)


def build_inbound_topic(toy_sn: str) -> str:
    return f"/openapi/folotoy/{toy_sn}/thing/command/call"


def build_outbound_topic(toy_sn: str) -> str:
    return f"/openapi/folotoy/{toy_sn}/thing/command/callAck"


def build_notification_topic(toy_sn: str) -> str:
    return f"/openapi/folotoy/{toy_sn}/thing/event/post"


def build_client_id(toy_sn: str) -> str:
    """Use `openapi:` prefix to distinguish from the toy's own connection."""
    return f"openapi:{toy_sn}"
