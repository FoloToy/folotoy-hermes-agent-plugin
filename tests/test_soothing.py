from folotoy_hermes_plugin.soothing import create_soothing_picker, pick_soothing_reply


def test_picker_no_repeats_within_pool():
    pick = create_soothing_picker("讲个故事")
    seen = set()
    # 5 candidates in the "故事" intent — 5 picks should be all distinct.
    for _ in range(5):
        v = pick()
        assert v not in seen
        seen.add(v)


def test_picker_default_when_no_match():
    pick = create_soothing_picker("xyz random")
    v = pick()
    assert isinstance(v, str) and v


def test_pick_soothing_reply_callable():
    assert isinstance(pick_soothing_reply("你好"), str)
