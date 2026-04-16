# folotoy-hermes-plugin

Empower your [FoloToy](https://folotoy.com) smart toy with the [Hermes agent](https://github.com/NousResearch/hermes-agent).

```
FoloToy Toy  <──MQTT──>  FoloToy MQTT Broker  <──MQTT──>  Plugin  <──>  Hermes gateway
```

The plugin adds FoloToy as a first-class messaging platform in Hermes, alongside Telegram, Discord, Signal, etc. Toys send voice → STT → `chat_input`, the plugin forwards it to the Hermes agent, and streams replies back as TTS-ready sentences via `chat_output`.

## How this differs from the OpenClaw plugin

OpenClaw exposes a runtime plugin API — you `npm install` a channel plugin and it registers itself. Hermes does **not** have a runtime plugin API for messaging platforms; every platform is wired into the `Platform` enum, the adapter factory, auth maps, toolsets, prompt hints and cron delivery maps (see `gateway/platforms/ADDING_A_PLATFORM.md` in hermes-agent).

So this plugin ships as two pieces:

1. **A Python package** (`folotoy_hermes_plugin`) that provides `FolotoyAdapter` — a `BasePlatformAdapter` subclass handling MQTT, sentence streaming, soothing replies and markdown stripping.
2. **An installer** (`folotoy-hermes-plugin install`) that idempotently patches a local `hermes-agent` checkout with the eight integration points required to register `Platform.FOLOTOY`.

## Install

```bash
# 1. Patch your hermes-agent checkout
pip install folotoy-hermes-plugin
folotoy-hermes-plugin install --hermes-root ~/src/hermes-agent

# 2. Install this package into the hermes venv so the adapter is importable
cd ~/src/hermes-agent
pip install folotoy-hermes-plugin aiomqtt

# 3. Configure the toy
export FOLOTOY_TOY_SN=your-toy-sn
export FOLOTOY_TOY_KEY=your-toy-key
export FOLOTOY_MQTT_HOST=f.folotoy.cn   # prod; see Environments below

# 4. Start hermes
./hermes
```

## Configuration

Both auth flows from the OpenClaw plugin are supported.

### Flow 2 — Direct SN + Key (default)

| Env var | Description |
|---|---|
| `FOLOTOY_TOY_SN` | Toy serial number (also MQTT username) |
| `FOLOTOY_TOY_KEY` | Toy key (MQTT password) |
| `FOLOTOY_MQTT_HOST` | Broker host (default `f.folotoy.cn`) |
| `FOLOTOY_MQTT_PORT` | Broker port (default `1883`) |

### Flow 1 — HTTP API login

| Env var | Description |
|---|---|
| `FOLOTOY_FLOW` | `api` |
| `FOLOTOY_TOY_SN` | Toy SN |
| `FOLOTOY_API_URL` | FoloToy API base URL (default `https://api.folotoy.cn`) |
| `FOLOTOY_API_KEY` | Bearer token |

### Tuning

| Env var | Default | |
|---|---|---|
| `FOLOTOY_SENTENCE_SPLIT_ENABLED` | `true` | Stream replies sentence-by-sentence |
| `FOLOTOY_SENTENCE_SPLIT_DELIMITERS` | `！。？；!.?;~` | Sentence delimiters |
| `FOLOTOY_SOOTHING_LOOP_ENABLED` | `true` | Pre-agent "let me think…" replies |
| `FOLOTOY_SOOTHING_LOOP_INTERVAL_MS` | `3000` | Interval between soothing replies |
| `FOLOTOY_SOOTHING_LOOP_MAX_COUNT` | `3` | Max soothing replies per turn |
| `FOLOTOY_ALLOWED_USERS` | — | Comma-separated toy SNs allowed to talk to the agent |
| `FOLOTOY_ALLOW_ALL_USERS` | — | `true` to allow any toy |

## MQTT Topics

```
Inbound      (Toy → Plugin):  /openapi/folotoy/{sn}/thing/command/call
Outbound     (Plugin → Toy):  /openapi/folotoy/{sn}/thing/command/callAck
Notification (Plugin → Toy):  /openapi/folotoy/{sn}/thing/event/post
```

`clientId` is `openapi:{toy_sn}` to distinguish from the toy's own connection. Failed connections use exponential backoff (1s → 60s cap, reset on success).

## Message format

**Toy → Plugin (inbound)**

```json
{"msgId":1,"identifier":"chat_input","inputParams":{"text":"你好","recording_id":100}}
```

**Plugin → Toy (outbound)** — one `chat_output` per sentence, `order` auto-incrementing. An `is_finished:true` marker closes the reply.

```json
{"msgId":1,"identifier":"chat_output","outParams":{"content":"你好！","recording_id":100,"order":1,"is_finished":false}}
```

**Plugin → Toy (notification)** — proactive messages (cron jobs, reminders):

```json
{"msgId":1,"identifier":"send_notification","outParams":{"text":"该喝水啦"}}
```

## Features

- **Sentence-level streaming.** First sentence flushes on the first delimiter for minimum TTFS; subsequent sentences require 20 → 30 → … → 100 chars before splitting. Force-flush at 200 chars if no delimiter seen.
- **Soothing replies.** Immediate `order=1` ack using a per-intent candidate pool (12 categories × 5 candidates, no repeats within a turn). Looped soothing replies keep the toy talking while the agent composes its first chunk.
- **Markdown stripping.** All outbound text is stripped of headings, emphasis, lists, code blocks, links and URLs before being sent to TTS.
- **Exponential-backoff reconnect.** 1s → 60s, resets on success.
- **Platform prompt hint.** Teaches the agent to reply in TTS-friendly plain text when talking through a toy.
- **Cron delivery.** `cronjob(deliver="folotoy", ...)` publishes notifications via the `event/post` topic.

## Environments

| Environment | MQTT Host | Port |
|---|---|---|
| Development | `198.19.249.25` | 1883 |
| Testing | `f.qrc92.cn` | 1883 |
| Production | `f.folotoy.cn` | 1883 |

## Development

```bash
pip install -e '.[dev]'
pytest
```

The tests exercise MQTT helpers, soothing picker, sentence splitter and markdown stripping in isolation — no hermes-agent checkout required.

## License

MIT
