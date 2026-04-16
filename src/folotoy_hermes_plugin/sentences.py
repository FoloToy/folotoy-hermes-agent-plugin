"""Sentence-level streaming splitter.

First sentence: split on any delimiter (fast first response). Subsequent
sentences require a minimum length that grows with each sentence (base 20
chars, +10 per sentence, capped at 100). If the buffer holds 200+ chars
without a delimiter, force-flush on the last space or ASCII/CJK comma.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import List, Optional

FORCE_FLUSH_LEN = 200


@dataclass
class SentenceSplitter:
    delimiters: str = "！。？；!.?;~"
    enabled: bool = True
    _buffer: str = ""
    _sentence_count: int = 0
    _regex: Optional[re.Pattern] = field(init=False, default=None)

    def __post_init__(self) -> None:
        if self.enabled:
            escaped = re.escape(self.delimiters)
            self._regex = re.compile(f"[{escaped}]")

    def feed(self, text: str) -> List[str]:
        """Add text to the buffer and return any complete sentences."""
        self._buffer += text
        if not self.enabled:
            return []
        return self._drain()

    def flush_remaining(self) -> str:
        """Return whatever's left in the buffer (no minimum)."""
        remaining = self._buffer.strip()
        self._buffer = ""
        return remaining

    def _min_len(self) -> int:
        if self._sentence_count == 0:
            return 0
        return min(100, 20 + (self._sentence_count - 1) * 10)

    def _drain(self) -> List[str]:
        out: List[str] = []
        assert self._regex is not None
        while True:
            min_len = self._min_len()
            search_from = max(0, min_len - 1)
            idx = -1
            if search_from < len(self._buffer):
                m = self._regex.search(self._buffer, search_from)
                if m:
                    idx = m.start()

            if idx != -1:
                sentence = self._buffer[: idx + 1].strip()
                self._buffer = self._buffer[idx + 1 :]
                if sentence:
                    out.append(sentence)
                    self._sentence_count += 1
                continue

            if len(self._buffer) >= FORCE_FLUSH_LEN:
                cut = FORCE_FLUSH_LEN
                last_space = self._buffer.rfind(" ", 0, FORCE_FLUSH_LEN)
                last_comma = self._buffer.rfind("，", 0, FORCE_FLUSH_LEN)
                last_break = max(last_space, last_comma)
                if last_break > FORCE_FLUSH_LEN // 2:
                    cut = last_break + 1
                sentence = self._buffer[:cut].strip()
                self._buffer = self._buffer[cut:]
                if sentence:
                    out.append(sentence)
                    self._sentence_count += 1
                continue

            break
        return out
