from folotoy_hermes_plugin.strip_markdown import strip_markdown


def test_plain_text_unchanged():
    assert strip_markdown("hello world") == "hello world"


def test_removes_common_markdown():
    md = "# Heading\n**bold** _italic_ `code` [link](http://x) https://y"
    out = strip_markdown(md)
    assert "Heading" in out
    assert "bold" in out and "italic" in out
    assert "code" in out
    assert "link" in out
    assert "http" not in out
    assert "#" not in out


def test_strips_code_fences():
    md = "before\n```python\nprint(1)\n```\nafter"
    out = strip_markdown(md)
    assert "print" not in out
    assert "before" in out and "after" in out


def test_removes_list_markers():
    md = "- one\n- two\n1. three"
    out = strip_markdown(md)
    assert "one" in out and "two" in out and "three" in out
    assert out.count("-") == 0
