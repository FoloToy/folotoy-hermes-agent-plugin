"""Soothing acknowledgment replies for FoloToy.

12 intent categories, 5 candidates each — one is chosen at random.
Principles: convey "I heard you + I'm working on it", no time promises.
Ported from the OpenClaw TypeScript plugin.
"""
from __future__ import annotations

import random
import re
from typing import Callable, List, Optional, Pattern

_INTENT_RULES: list[tuple[Pattern, list[str]]] = [
    (re.compile(r"难过|伤心|哭|不开心|委屈"), [
        "抱抱你，我在认真听呢，让我想想怎么说...",
        "别难过，我陪着你，让我想一会儿...",
        "嗯，我听到了，给我点时间好好想想怎么帮你",
        "你说的我都记住了，让我想想...",
        "我在认真想呢，你先缓缓",
    ]),
    (re.compile(r"生气|愤怒|烦|讨厌|气死"), [
        "我理解你，让我想想怎么帮你...",
        "消消气，我在认真想办法呢",
        "听到了，让我好好想一下...",
        "别气别气，我来帮你想想，给我一点时间",
        "嗯，你说的我记住了，我想一下",
    ]),
    (re.compile(r"累|疲|困|害怕|怕"), [
        "辛苦了，让我想想怎么帮你...",
        "别怕，有我在呢，我想一下",
        "你先歇歇，让我帮你想想办法...",
        "我在想办法呢，你先放松一下",
        "嗯嗯，我在认真想怎么帮你...",
    ]),
    (re.compile(r"故事|story", re.IGNORECASE), [
        "让我好好想一个故事...",
        "嗯，我在想一个好听的故事呢",
        "让我想想讲什么好...",
        "我在脑子里翻故事书呢，等等我",
        "故事嘛，得好好想一个才行...",
    ]),
    (re.compile(r"唱|歌|音乐|播放|儿歌"), [
        "让我想想唱什么好...",
        "嗯，我在选歌呢，等我一下",
        "我清清嗓子，想想唱什么...",
        "让我找一首好听的...",
        "好嘞，让我想想唱哪首",
    ]),
    (re.compile(r"笑话|joke|搞笑|好笑", re.IGNORECASE), [
        "让我想一个好笑的...",
        "嗯，我在想笑话呢，先憋住",
        "好嘞，让我想一个逗你乐的...",
        "笑话嘛，得想一个真正好笑的才行...",
        "让我翻翻我的笑话本...",
    ]),
    (re.compile(r"为什么|怎么|什么是|古诗|诗|背"), [
        "好问题，让我好好想想...",
        "嗯，这个问题我得想一下",
        "让我仔细想想怎么跟你解释...",
        "这个嘛，让我想一想...",
        "嗯，让我好好想想这个",
    ]),
    (re.compile(r"继续|接着|然后呢|后来|下一个"), [
        "让我接着往下想...",
        "嗯，后面的我得好好想想",
        "让我理理思路...",
        "好嘞，让我想想后面怎么接",
        "我在想呢，等一下",
    ]),
    (re.compile(r"你好|嗨|hello|hi\b|hey|哈喽", re.IGNORECASE), [
        "来啦，让我想想说什么...",
        "嘿，你来啦，让我想想...",
        "我在呢，让我想想跟你说什么好",
        "哎，来了，给我一点时间想想",
        "哈，你来啦，让我想一下...",
    ]),
    (re.compile(r"关机|睡|拜拜|再见|bye|晚安", re.IGNORECASE),
     ["好嘞~", "嗯嗯~", "好的~", "哦~", "嗯~"]),
    (re.compile(r"网络|配网|wifi|蓝牙|连接", re.IGNORECASE), [
        "让我想想怎么帮你...",
        "嗯，这个我得想一下",
        "让我看看怎么办...",
        "我在想呢，等一下",
        "嗯，给我一点时间想想",
    ]),
    (re.compile(r"天气|新闻|时间|几点|日期|查|搜"), [
        "我去帮你查一查...",
        "好的，我来查一下",
        "稍等，我帮你看看",
        "我去查一下，等我一秒",
        "让我来查查看",
    ]),
]

_DEFAULT_CANDIDATES = [
    "让我想一想...",
    "嗯嗯，让我想想怎么回答你",
    "好嘞，我想一下",
    "嗯，给我一点时间想想",
    "让我好好想想...",
]


def create_soothing_picker(text: Optional[str] = None) -> Callable[[], str]:
    """Return a picker that cycles candidates without repeats, then reshuffles."""
    pool: List[str] = _DEFAULT_CANDIDATES
    if text:
        for pattern, candidates in _INTENT_RULES:
            if pattern.search(text):
                pool = candidates
                break

    queue: List[str] = []

    def pick() -> str:
        nonlocal queue
        if not queue:
            queue = list(pool)
            random.shuffle(queue)
        return queue.pop()

    return pick


def pick_soothing_reply(text: Optional[str] = None) -> str:
    return create_soothing_picker(text)()
