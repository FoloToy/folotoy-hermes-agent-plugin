"""`folotoy-hermes-plugin` CLI — install/pair helpers."""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from .installer import PatchError, install


def _cmd_install(args: argparse.Namespace) -> int:
    hermes_root = Path(args.hermes_root).expanduser()
    try:
        actions = install(hermes_root)
    except PatchError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    if not actions:
        print("FoloToy already installed — no changes made.")
        return 0
    print("Applied patches:")
    for a in actions:
        print(f"  - {a}")
    print(
        "\nNext steps:\n"
        "  1. pip install folotoy-hermes-plugin (inside your hermes venv)\n"
        "  2. Set FOLOTOY_TOY_SN / FOLOTOY_TOY_KEY (or FOLOTOY_API_KEY) env vars\n"
        "  3. Restart the hermes gateway"
    )
    return 0


def _cmd_pair(args: argparse.Namespace) -> int:
    """Interactive QR pairing via the FoloToy pair API — stub for now."""
    base = os.getenv("PAIR_API_BASE", "https://pair.folotoy.com")
    print(f"Pairing via {base} is not yet implemented in the Python port.")
    print("Set FOLOTOY_TOY_SN and FOLOTOY_TOY_KEY manually for now.")
    return 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="folotoy-hermes-plugin")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_install = sub.add_parser("install", help="Patch a hermes-agent checkout")
    p_install.add_argument("--hermes-root", required=True,
                           help="Path to hermes-agent repo")
    p_install.set_defaults(func=_cmd_install)

    p_pair = sub.add_parser("pair", help="Pair a FoloToy toy via QR code")
    p_pair.set_defaults(func=_cmd_pair)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
