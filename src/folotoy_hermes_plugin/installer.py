"""Patch a local hermes-agent checkout to register the FoloToy platform.

Hermes has no runtime plugin API for messaging platforms; new platforms
must be wired into the Platform enum, the adapter factory, and a handful
of maps. This installer applies those edits idempotently so the FoloToy
adapter can be selected via `FOLOTOY_TOY_SN` env vars.

Each edit is guarded by a marker so re-running the installer is a no-op.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import Callable

MARKER = "# folotoy-plugin"


class PatchError(RuntimeError):
    pass


def install(hermes_root: Path) -> list[str]:
    """Apply all patches. Returns a list of human-readable actions taken."""
    root = Path(hermes_root).resolve()
    if not (root / "gateway" / "config.py").is_file():
        raise PatchError(f"{root} does not look like a hermes-agent checkout")

    actions: list[str] = []
    for step in _STEPS:
        msg = step(root)
        if msg:
            actions.append(msg)
    return actions


def _edit(path: Path, fn: Callable[[str], tuple[str, str | None]]) -> str | None:
    """Read, transform, conditionally write. `fn` returns (new_text, action_msg)."""
    text = path.read_text(encoding="utf-8")
    if MARKER in text and "folotoy" in text.lower():
        # Best-effort idempotency: any patch must add the MARKER when changing
        # a file, so seeing it is enough to skip.
        return None
    new_text, action = fn(text)
    if action is None:
        return None
    path.write_text(new_text, encoding="utf-8")
    return f"{path}: {action}"


# ---------------------------------------------------------------------------
# individual patch steps
# ---------------------------------------------------------------------------

def _patch_platform_enum(root: Path) -> str | None:
    path = root / "gateway" / "config.py"
    text = path.read_text(encoding="utf-8")
    if "FOLOTOY" in text:
        return None
    # Insert before the closing of the Platform enum. Anchor on QQBOT (last).
    new = re.sub(
        r'(    QQBOT = "qqbot"\n)',
        r'\1    FOLOTOY = "folotoy"  ' + MARKER + '\n',
        text,
        count=1,
    )
    if new == text:
        raise PatchError("could not locate Platform enum tail (QQBOT)")
    path.write_text(new, encoding="utf-8")
    return f"{path}: added Platform.FOLOTOY"


def _patch_env_overrides(root: Path) -> str | None:
    path = root / "gateway" / "config.py"
    text = path.read_text(encoding="utf-8")
    if "FOLOTOY_TOY_SN" in text:
        return None
    block = f'''
    # FoloToy  {MARKER}
    folotoy_sn = os.getenv("FOLOTOY_TOY_SN")
    if folotoy_sn:
        if Platform.FOLOTOY not in config.platforms:
            config.platforms[Platform.FOLOTOY] = PlatformConfig()
        pcfg = config.platforms[Platform.FOLOTOY]
        pcfg.enabled = True
        pcfg.extra["toy_sn"] = folotoy_sn
        for key, env in (
            ("flow", "FOLOTOY_FLOW"),
            ("toy_key", "FOLOTOY_TOY_KEY"),
            ("api_url", "FOLOTOY_API_URL"),
            ("api_key", "FOLOTOY_API_KEY"),
            ("mqtt_host", "FOLOTOY_MQTT_HOST"),
            ("mqtt_port", "FOLOTOY_MQTT_PORT"),
        ):
            v = os.getenv(env)
            if v:
                pcfg.extra[key] = v
        pcfg.home_channel = HomeChannel(
            platform=Platform.FOLOTOY, chat_id=folotoy_sn, name=folotoy_sn,
        )
'''
    # Append near end of _apply_env_overrides — before the final return in that fn.
    anchor = "def _apply_env_overrides"
    if anchor not in text:
        raise PatchError("cannot find _apply_env_overrides")
    # Insert at the end of that function: find the next top-level `def ` after anchor.
    start = text.index(anchor)
    # Find the next `\ndef ` at column 0 after the function body.
    m = re.search(r"\ndef [A-Za-z_]", text[start + len(anchor):])
    if not m:
        raise PatchError("cannot find end of _apply_env_overrides")
    insert_at = start + len(anchor) + m.start()
    new = text[:insert_at] + block + text[insert_at:]
    path.write_text(new, encoding="utf-8")
    return f"{path}: added FOLOTOY env override block"


def _patch_factory(root: Path) -> str | None:
    path = root / "gateway" / "run.py"
    text = path.read_text(encoding="utf-8")
    if "Platform.FOLOTOY" in text:
        return None
    snippet = f'''    elif platform == Platform.FOLOTOY:  {MARKER}
        from folotoy_hermes_plugin.adapter import FolotoyAdapter, check_folotoy_requirements
        if not check_folotoy_requirements():
            logger.warning("FoloToy: aiomqtt or FOLOTOY_TOY_SN missing")
            return None
        return FolotoyAdapter(config)
'''
    # Insert before the final `else:` or return None of _create_adapter.
    m = re.search(
        r"(def _create_adapter[\s\S]+?)(\n    return None\n)", text,
    )
    if not m:
        # try different tail
        m = re.search(
            r"(def _create_adapter[\s\S]+?)(\n    else:\n        return None)", text,
        )
    if not m:
        raise PatchError("cannot find _create_adapter tail in gateway/run.py")
    new = text[: m.end(1)] + "\n" + snippet + text[m.end(1):]
    path.write_text(new, encoding="utf-8")
    return f"{path}: wired FolotoyAdapter into _create_adapter"


def _patch_auth_maps(root: Path) -> str | None:
    path = root / "gateway" / "run.py"
    text = path.read_text(encoding="utf-8")
    if 'FOLOTOY_ALLOWED_USERS' in text:
        return None
    text2 = text
    for src, add in (
        ('platform_env_map = {',
         f'platform_env_map = {{\n        Platform.FOLOTOY: "FOLOTOY_ALLOWED_USERS",  {MARKER}'),
        ('platform_allow_all_map = {',
         f'platform_allow_all_map = {{\n        Platform.FOLOTOY: "FOLOTOY_ALLOW_ALL_USERS",  {MARKER}'),
    ):
        if src in text2:
            text2 = text2.replace(src, add, 1)
    if text2 == text:
        return None
    path.write_text(text2, encoding="utf-8")
    return f"{path}: added FOLOTOY to authorization maps"


def _patch_prompt_hints(root: Path) -> str | None:
    path = root / "agent" / "prompt_builder.py"
    if not path.is_file():
        return None
    text = path.read_text(encoding="utf-8")
    if '"folotoy"' in text and "FoloToy" in text:
        return None
    if "PLATFORM_HINTS" not in text:
        return None
    hint = (
        '    "folotoy": (  ' + MARKER + '\n'
        '        "You are speaking through a FoloToy smart toy. "\n'
        '        "Your reply is converted to speech (TTS) — reply in plain text only. "\n'
        '        "No markdown, no bullet points, no numbered lists, no code, no URLs. "\n'
        '        "Use a warm, conversational tone suited to a child listener."\n'
        '    ),\n'
    )
    new = re.sub(
        r"(PLATFORM_HINTS\s*=\s*\{\n)",
        r"\1" + hint,
        text,
        count=1,
    )
    if new == text:
        return None
    path.write_text(new, encoding="utf-8")
    return f"{path}: added FoloToy PLATFORM_HINTS entry"


def _patch_toolsets(root: Path) -> str | None:
    path = root / "toolsets.py"
    if not path.is_file():
        return None
    text = path.read_text(encoding="utf-8")
    if '"hermes-folotoy"' in text:
        return None
    new = text
    # Add named toolset entry after hermes-telegram or similar anchor.
    if '"hermes-telegram"' in new:
        snippet = (
            '    "hermes-folotoy": {  ' + MARKER + '\n'
            '        "description": "FoloToy toy bot toolset",\n'
            '        "tools": _HERMES_CORE_TOOLS,\n'
            '        "includes": [],\n'
            '    },\n'
        )
        new = new.replace('"hermes-telegram":', snippet + '    "hermes-telegram":', 1)
    # Add to hermes-gateway composite
    new = re.sub(
        r'("hermes-gateway":\s*\{\s*"includes":\s*\[)([^\]]*?)(\])',
        lambda m: m.group(1) + m.group(2).rstrip() + ', "hermes-folotoy"' + m.group(3),
        new,
        count=1,
    )
    if new == text:
        return None
    path.write_text(new, encoding="utf-8")
    return f"{path}: registered hermes-folotoy toolset"


def _patch_send_message_tool(root: Path) -> str | None:
    path = root / "tools" / "send_message_tool.py"
    if not path.is_file():
        return None
    text = path.read_text(encoding="utf-8")
    if '"folotoy"' in text:
        return None
    new = re.sub(
        r'(platform_map\s*=\s*\{\s*\n)',
        r'\1        "folotoy": Platform.FOLOTOY,  ' + MARKER + '\n',
        text,
        count=1,
    )
    if new == text:
        return None
    path.write_text(new, encoding="utf-8")
    return f"{path}: added folotoy to send_message_tool.platform_map"


def _patch_cron(root: Path) -> str | None:
    path = root / "cron" / "scheduler.py"
    if not path.is_file():
        return None
    text = path.read_text(encoding="utf-8")
    if '"folotoy"' in text:
        return None
    new = re.sub(
        r'(platform_map\s*=\s*\{\s*\n)',
        r'\1            "folotoy": Platform.FOLOTOY,  ' + MARKER + '\n',
        text,
        count=1,
    )
    if new == text:
        return None
    path.write_text(new, encoding="utf-8")
    return f"{path}: added folotoy to cron scheduler.platform_map"


_STEPS: list[Callable[[Path], str | None]] = [
    _patch_platform_enum,
    _patch_env_overrides,
    _patch_factory,
    _patch_auth_maps,
    _patch_prompt_hints,
    _patch_toolsets,
    _patch_send_message_tool,
    _patch_cron,
]
