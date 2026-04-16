"""Strip Markdown / rich-text formatting for TTS.

Designed to be safe for streaming chunks — removes syntax characters
individually rather than matching complete open/close patterns, so partial
markdown across chunks is handled correctly. Plain text passes through.
"""
from __future__ import annotations

import re

_PATTERNS: list[tuple[re.Pattern, str]] = [
    (re.compile(r"```[\s\S]*?```"), ""),              # complete code blocks
    (re.compile(r"```"), ""),                          # leftover fences
    (re.compile(r"`"), ""),                            # inline code ticks
    (re.compile(r"!\[([^\]]*)\]\([^)]*\)"), r"\1"),    # images → alt
    (re.compile(r"\[([^\]]*)\]\([^)]*\)"), r"\1"),     # links → text
    (re.compile(r"https?://\S+"), ""),                 # bare urls
    (re.compile(r"^#{1,6}\s*", re.MULTILINE), ""),     # headings
    (re.compile(r"[*_~]+"), ""),                       # emphasis markers
    (re.compile(r"^>\s?", re.MULTILINE), ""),          # blockquotes
    (re.compile(r"^-{3,}\s*$", re.MULTILINE), ""),     # hr
    (re.compile(r"^[\s]*[-+]\s+", re.MULTILINE), ""),  # ul markers
    (re.compile(r"^[\s]*\d+\.\s+", re.MULTILINE), ""), # ol markers
    (re.compile(r"<[^>]+>"), ""),                      # html tags
    (re.compile(r" {2,}"), " "),                       # collapse spaces
    (re.compile(r"\n{3,}"), "\n\n"),                   # collapse blank lines
]


def strip_markdown(text: str) -> str:
    for pat, rep in _PATTERNS:
        text = pat.sub(rep, text)
    return text.strip()
