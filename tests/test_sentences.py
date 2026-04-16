from folotoy_hermes_plugin.sentences import SentenceSplitter


def test_first_sentence_flushes_on_first_punctuation():
    s = SentenceSplitter()
    out = s.feed("你好！")
    assert out == ["你好！"]


def test_subsequent_sentences_require_minimum_length():
    s = SentenceSplitter()
    # First sentence: flushed immediately on punctuation.
    assert s.feed("嗨。") == ["嗨。"]
    # Second sentence must be >= 20 chars — short text stays buffered.
    assert s.feed("短。") == []
    # Pad to reach min length.
    out = s.feed("x" * 25 + "。")
    assert out and out[0].endswith("。")


def test_force_flush_without_delimiter():
    s = SentenceSplitter()
    # First sentence has no minimum, but we also need no delimiter — so
    # the force-flush path triggers only once 200+ chars accumulate.
    assert s.feed("a") == []
    out = s.feed("x" * 250)
    assert out  # flushed


def test_disabled_splitter_buffers_everything():
    s = SentenceSplitter(enabled=False)
    assert s.feed("hello! world.") == []
    assert s.flush_remaining() == "hello! world."


def test_flush_remaining_trims():
    s = SentenceSplitter()
    s.feed("tail no punct")
    assert s.flush_remaining() == "tail no punct"
