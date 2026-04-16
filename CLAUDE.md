# CLAUDE.md

Guidance for Claude Code when working in this repo.

## Commands

```bash
pip install -e '.[dev]'        # editable install + test deps
pytest                          # run all tests
pytest tests/test_sentences.py  # single file

# Patch a hermes-agent checkout with FoloToy platform integration
folotoy-hermes-plugin install --hermes-root <path>
```

## Project Overview

Python port of `folotoy-openclaw-plugin` targeting the Hermes agent
(https://github.com/NousResearch/hermes-agent). Unlike OpenClaw, Hermes has
no runtime plugin API for messaging platforms, so this repo ships:

1. `folotoy_hermes_plugin.adapter.FolotoyAdapter` — a `BasePlatformAdapter`
   subclass bridging MQTT ↔ Hermes gateway.
2. `folotoy_hermes_plugin.installer` — idempotent patcher that edits a
   hermes-agent checkout to register `Platform.FOLOTOY` at the 8 required
   integration points (enum, env overrides, adapter factory, auth maps,
   prompt hints, toolsets, send_message_tool, cron scheduler).

The adapter is intentionally hermes-agnostic at import time: the base
class is imported lazily inside `_build_adapter_class()` so unit tests
can import `folotoy_hermes_plugin` without having hermes-agent installed.

## Architecture

```
FoloToy Toy <──MQTT──> FoloToy Broker <──MQTT──> FolotoyAdapter <──> Hermes gateway
```

Inbound `chat_input` messages are translated into `MessageEvent` objects
dispatched to the gateway. Outbound agent replies go through `.send()`,
which is sentence-split, markdown-stripped, and published one
`chat_output` per sentence followed by an `is_finished:true` marker.

Proactive `.send()` calls (no active inbound reply state) are routed to
the `event/post` topic as `send_notification` instead.

## Key modules

- `adapter.py` — FolotoyAdapter, per-turn `_ReplyState`, soothing loop
- `mqtt.py` — credential resolution (direct + API flows) and topic builders
- `sentences.py` — streaming sentence splitter (growing min length, force-flush)
- `soothing.py` — intent-matched soothing picker with no-repeat queue
- `strip_markdown.py` — TTS-safe markdown removal
- `config.py` — `FolotoyConfig` dataclass (env vars + PlatformConfig.extra)
- `installer.py` — hermes-agent source patches
- `cli.py` — `folotoy-hermes-plugin install|pair`

## Testing

Pure-logic modules (sentences, soothing, strip_markdown, mqtt helpers,
config) have unit tests. The adapter class itself is not unit-tested
because it depends on hermes internals — cover end-to-end via a manual
integration test against a live broker.
