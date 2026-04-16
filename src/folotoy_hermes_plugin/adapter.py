"""FoloToy <-> Hermes platform adapter.

Bridges a FoloToy toy (over MQTT via the FoloToy OpenAPI broker) into the
Hermes gateway. Each configured toy SN is its own chat_id; toys send
`chat_input` and receive `chat_output` sentences plus a final is_finished
marker. Proactive notifications use the `send_notification` identifier on
the `event/post` topic.

This module has no hard dependency on the hermes codebase at import time —
the Hermes base class is imported lazily so unit tests can exercise the
MQTT/sentence/soothing logic in isolation.
"""
from __future__ import annotations

import asyncio
import itertools
import json
import logging
from typing import Any, Dict, Optional

from .config import (
    DEFAULT_SENTENCE_SPLIT_DELIMITERS,
    DEFAULT_SENTENCE_SPLIT_ENABLED,
    DEFAULT_SOOTHING_LOOP_ENABLED,
    DEFAULT_SOOTHING_LOOP_INTERVAL_MS,
    DEFAULT_SOOTHING_LOOP_MAX_COUNT,
    FolotoyConfig,
)
from .mqtt import (
    MqttCredentials,
    build_client_id,
    build_inbound_topic,
    build_notification_topic,
    build_outbound_topic,
    resolve_credentials,
)
from .sentences import SentenceSplitter
from .soothing import create_soothing_picker
from .strip_markdown import strip_markdown

logger = logging.getLogger(__name__)

INITIAL_RECONNECT_MS = 1000
MAX_RECONNECT_MS = 60_000


def check_folotoy_requirements() -> bool:
    """Return True when `aiomqtt` is importable and a toy SN is configured."""
    try:
        import aiomqtt  # noqa: F401
    except ImportError:
        return False
    import os
    return bool(os.getenv("FOLOTOY_TOY_SN"))


def _make_adapter_base():
    """Import hermes lazily so this package can be imported without hermes installed."""
    from gateway.config import Platform, PlatformConfig  # type: ignore
    from gateway.platforms.base import (  # type: ignore
        BasePlatformAdapter,
        MessageEvent,
        MessageType,
        SendResult,
    )
    return BasePlatformAdapter, MessageEvent, MessageType, SendResult, Platform, PlatformConfig


class FolotoyAdapter:
    """Platform adapter — real class is built at import of this module's caller.

    We dynamically subclass the hermes base so importing `FolotoyAdapter`
    resolves to a class bound to the user's hermes install at construction
    time.
    """

    def __new__(cls, config, *a, **kw):
        real = _build_adapter_class()
        return real(config, *a, **kw)


def _build_adapter_class():
    (
        BasePlatformAdapter,
        MessageEvent,
        MessageType,
        SendResult,
        Platform,
        _PlatformConfig,
    ) = _make_adapter_base()

    if not hasattr(Platform, "FOLOTOY"):
        raise RuntimeError(
            "Platform.FOLOTOY is not registered on this hermes install. "
            "Run `folotoy-hermes-plugin install --hermes-root <path>` to patch it in."
        )

    class _FolotoyAdapter(BasePlatformAdapter):
        MAX_MESSAGE_LENGTH = 4096

        def __init__(self, config):
            super().__init__(config, Platform.FOLOTOY)
            self.cfg: FolotoyConfig = FolotoyConfig.from_env(dict(config.extra or {}))
            self._creds: Optional[MqttCredentials] = None
            self._client = None  # aiomqtt.Client
            self._reader_task: Optional[asyncio.Task] = None
            self._msg_id_counter = itertools.count(1)
            # track per-toy per-inbound state to interleave outbound messages
            self._active_replies: Dict[str, "_ReplyState"] = {}

        # ------------------------------------------------------------------
        # connect / disconnect
        # ------------------------------------------------------------------

        async def connect(self) -> bool:
            if not self.cfg.toy_sn:
                logger.error("[folotoy] toy_sn not configured")
                return False
            try:
                self._creds = await resolve_credentials(self.cfg)
            except Exception as e:
                logger.error("[folotoy] credential resolution failed: %s", e)
                return False

            self._reader_task = asyncio.create_task(self._run_mqtt())
            # Wait briefly for the initial connection to establish before
            # declaring success. The reader loop keeps running for reconnects.
            for _ in range(50):
                if self.is_connected:
                    return True
                await asyncio.sleep(0.1)
            # Connection attempt is still in-flight — return True anyway so
            # gateway proceeds; reconnect loop will keep trying.
            return True

        async def disconnect(self) -> None:
            if self._reader_task:
                self._reader_task.cancel()
                try:
                    await self._reader_task
                except asyncio.CancelledError:
                    pass
                except Exception:
                    pass
                self._reader_task = None
            self._mark_disconnected()
            logger.info("[folotoy] disconnected")

        async def _run_mqtt(self) -> None:
            """Run the MQTT subscribe loop with exponential backoff reconnect."""
            import aiomqtt

            assert self._creds is not None
            delay_ms = INITIAL_RECONNECT_MS
            inbound_topic = build_inbound_topic(self._creds.toy_sn)
            client_id = build_client_id(self._creds.toy_sn)

            while True:
                try:
                    async with aiomqtt.Client(
                        hostname=self.cfg.mqtt_host,
                        port=self.cfg.mqtt_port,
                        username=self._creds.username,
                        password=self._creds.password,
                        identifier=client_id,
                        clean_session=True,
                    ) as client:
                        self._client = client
                        self._mark_connected()
                        delay_ms = INITIAL_RECONNECT_MS
                        logger.info(
                            "[folotoy] connected to %s:%s, subscribing %s",
                            self.cfg.mqtt_host, self.cfg.mqtt_port, inbound_topic,
                        )
                        await client.subscribe(inbound_topic)
                        async for msg in client.messages:
                            await self._on_mqtt_message(bytes(msg.payload))
                except asyncio.CancelledError:
                    raise
                except Exception as e:
                    logger.warning("[folotoy] MQTT loop error, reconnecting: %s", e)
                finally:
                    self._client = None
                    self._mark_disconnected()

                # exponential backoff
                await asyncio.sleep(delay_ms / 1000)
                delay_ms = min(delay_ms * 2, MAX_RECONNECT_MS)

        # ------------------------------------------------------------------
        # inbound
        # ------------------------------------------------------------------

        async def _on_mqtt_message(self, payload: bytes) -> None:
            try:
                data = json.loads(payload.decode("utf-8"))
            except Exception:
                return
            if data.get("identifier") != "chat_input":
                return
            params = data.get("inputParams") or {}
            text = params.get("text")
            if not isinstance(text, str):
                return
            recording_id = params.get("recording_id", 0)
            inbound_msg_id = int(data.get("msgId") or next(self._msg_id_counter))

            assert self._creds is not None
            toy_sn = self._creds.toy_sn

            # Start a reply state tracking the order counter and in-flight
            # soothing/sentence streaming for this inbound msgId.
            state = _ReplyState(
                msg_id=inbound_msg_id,
                recording_id=recording_id,
                soothing_pick=create_soothing_picker(text),
                splitter=SentenceSplitter(
                    delimiters=self.cfg.sentence_split_delimiters
                    or DEFAULT_SENTENCE_SPLIT_DELIMITERS,
                    enabled=self.cfg.sentence_split_enabled
                    if self.cfg.sentence_split_enabled is not None
                    else DEFAULT_SENTENCE_SPLIT_ENABLED,
                ),
            )
            self._active_replies[toy_sn] = state

            # Send immediate soothing ack (order=1) before dispatching to agent.
            await self._publish_chat_output(toy_sn, state, state.soothing_pick())

            # Spawn a soothing-loop task that keeps the toy talking while the
            # agent is composing its first chunk.
            loop_enabled = (
                self.cfg.soothing_loop_enabled
                if self.cfg.soothing_loop_enabled is not None
                else DEFAULT_SOOTHING_LOOP_ENABLED
            )
            if loop_enabled:
                state.soothing_task = asyncio.create_task(
                    self._soothing_loop(toy_sn, state)
                )

            source = self.build_source(
                chat_id=toy_sn,
                chat_name=toy_sn,
                chat_type="dm",
                user_id=toy_sn,
                user_name=toy_sn,
            )
            event = MessageEvent(
                text=text,
                message_type=MessageType.TEXT,
                source=source,
                raw_message=data,
                message_id=str(inbound_msg_id),
            )
            task = asyncio.create_task(self.handle_message(event))
            self._background_tasks.add(task)
            task.add_done_callback(self._background_tasks.discard)

        async def _soothing_loop(self, toy_sn: str, state: "_ReplyState") -> None:
            interval = (self.cfg.soothing_loop_interval_ms
                        or DEFAULT_SOOTHING_LOOP_INTERVAL_MS) / 1000
            max_count = (self.cfg.soothing_loop_max_count
                         or DEFAULT_SOOTHING_LOOP_MAX_COUNT)
            sent = 0
            try:
                while sent < max_count and not state.llm_started:
                    await asyncio.sleep(interval)
                    if state.llm_started or state.finished:
                        return
                    sent += 1
                    await self._publish_chat_output(
                        toy_sn, state, state.soothing_pick()
                    )
            except asyncio.CancelledError:
                return

        # ------------------------------------------------------------------
        # outbound — called by hermes gateway
        # ------------------------------------------------------------------

        async def send(
            self,
            chat_id: str,
            content: str,
            reply_to: Optional[str] = None,
            metadata: Optional[Dict[str, Any]] = None,
        ) -> "SendResult":  # type: ignore[name-defined]
            if not self._client:
                return SendResult(success=False, error="MQTT not connected",
                                  retryable=True)

            text = strip_markdown(content or "")
            state = self._active_replies.get(chat_id)
            is_agent_reply = state is not None and not state.finished

            try:
                if is_agent_reply:
                    state.llm_started = True
                    if state.soothing_task:
                        state.soothing_task.cancel()
                        state.soothing_task = None
                    # stream as sentences
                    for sentence in state.splitter.feed(text):
                        await self._publish_chat_output(chat_id, state, sentence)
                    remaining = state.splitter.flush_remaining()
                    if remaining:
                        await self._publish_chat_output(chat_id, state, remaining)
                    await self._publish_finish(chat_id, state)
                    state.finished = True
                    self._active_replies.pop(chat_id, None)
                    return SendResult(success=True, message_id=str(state.msg_id))
                else:
                    # proactive notification — no active inbound context
                    return await self._send_notification(chat_id, text)
            except Exception as e:
                logger.error("[folotoy] send error: %s", e)
                return SendResult(success=False, error=str(e), retryable=True)

        async def send_typing(self, chat_id: str, metadata=None) -> None:
            # FoloToy has no typing indicator; soothing replies cover this.
            return None

        async def send_image(self, chat_id: str, image_url: str,
                             caption: Optional[str] = None,
                             metadata: Optional[Dict[str, Any]] = None) -> "SendResult":
            # Toys only render speech. Fall back to caption-as-text.
            if caption:
                return await self.send(chat_id, caption)
            return SendResult(success=False, error="images not supported")

        async def get_chat_info(self, chat_id: str) -> Dict[str, Any]:
            return {"name": chat_id, "type": "dm", "chat_id": chat_id}

        # ------------------------------------------------------------------
        # publish helpers
        # ------------------------------------------------------------------

        async def _publish_chat_output(
            self, toy_sn: str, state: "_ReplyState", content: str,
        ) -> None:
            if not self._client or not content:
                return
            state.order += 1
            payload = {
                "msgId": state.msg_id,
                "identifier": "chat_output",
                "outParams": {
                    "content": content,
                    "recording_id": state.recording_id,
                    "order": state.order,
                    "is_finished": False,
                },
            }
            topic = build_outbound_topic(toy_sn)
            await self._client.publish(topic, payload=json.dumps(payload, ensure_ascii=False))

        async def _publish_finish(self, toy_sn: str, state: "_ReplyState") -> None:
            if not self._client:
                return
            state.order += 1
            payload = {
                "msgId": state.msg_id,
                "identifier": "chat_output",
                "outParams": {
                    "content": "",
                    "recording_id": state.recording_id,
                    "order": state.order,
                    "is_finished": True,
                },
            }
            topic = build_outbound_topic(toy_sn)
            await self._client.publish(topic, payload=json.dumps(payload, ensure_ascii=False))

        async def _send_notification(self, toy_sn: str, text: str) -> "SendResult":
            if not self._client:
                return SendResult(success=False, error="not connected", retryable=True)
            msg_id = next(self._msg_id_counter)
            payload = {
                "msgId": msg_id,
                "identifier": "send_notification",
                "outParams": {"text": text},
            }
            topic = build_notification_topic(toy_sn)
            await self._client.publish(topic, payload=json.dumps(payload, ensure_ascii=False))
            return SendResult(success=True, message_id=str(msg_id))

    return _FolotoyAdapter


class _ReplyState:
    """Mutable state per inbound chat_input while the agent composes a reply."""

    __slots__ = (
        "msg_id", "recording_id", "order", "soothing_pick", "splitter",
        "llm_started", "finished", "soothing_task",
    )

    def __init__(self, msg_id: int, recording_id: int,
                 soothing_pick, splitter: SentenceSplitter):
        self.msg_id = msg_id
        self.recording_id = recording_id
        self.order = 0
        self.soothing_pick = soothing_pick
        self.splitter = splitter
        self.llm_started = False
        self.finished = False
        self.soothing_task: Optional[asyncio.Task] = None
