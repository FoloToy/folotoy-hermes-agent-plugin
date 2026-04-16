from folotoy_hermes_plugin.config import FolotoyConfig
from folotoy_hermes_plugin.mqtt import (
    build_client_id,
    build_inbound_topic,
    build_notification_topic,
    build_outbound_topic,
    direct_credentials,
)


def test_topics():
    assert build_inbound_topic("sn1") == "/openapi/folotoy/sn1/thing/command/call"
    assert build_outbound_topic("sn1") == "/openapi/folotoy/sn1/thing/command/callAck"
    assert build_notification_topic("sn1") == "/openapi/folotoy/sn1/thing/event/post"
    assert build_client_id("sn1") == "openapi:sn1"


def test_direct_credentials():
    cfg = FolotoyConfig(toy_sn="sn1", toy_key="key1")
    c = direct_credentials(cfg)
    assert c.username == "sn1" and c.password == "key1" and c.toy_sn == "sn1"


def test_config_from_env(monkeypatch):
    monkeypatch.setenv("FOLOTOY_TOY_SN", "abc")
    monkeypatch.setenv("FOLOTOY_TOY_KEY", "xyz")
    monkeypatch.setenv("FOLOTOY_MQTT_PORT", "18833")
    cfg = FolotoyConfig.from_env()
    assert cfg.toy_sn == "abc"
    assert cfg.toy_key == "xyz"
    assert cfg.mqtt_port == 18833
    assert cfg.flow == "direct"


def test_extra_overrides_env(monkeypatch):
    monkeypatch.setenv("FOLOTOY_TOY_SN", "fromenv")
    cfg = FolotoyConfig.from_env({"toy_sn": "fromextra"})
    assert cfg.toy_sn == "fromextra"
