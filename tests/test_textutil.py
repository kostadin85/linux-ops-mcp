from linux_ops_mcp.textutil import tail


def test_short_text_is_returned_unchanged():
    assert tail("a\nb", max_lines=10) == "a\nb"


def test_keeps_the_newest_lines_and_says_how_many_were_dropped():
    text = "\n".join(f"line {i}" for i in range(1, 11))
    assert tail(text, max_lines=3) == "[7 earlier line(s) omitted]\nline 8\nline 9\nline 10"


def test_character_budget_also_applies():
    text = "\n".join("x" * 100 for _ in range(10))
    result = tail(text, max_lines=10, max_chars=250)
    assert result.startswith("[8 earlier line(s) omitted]")
    assert result.count("x" * 100) == 2
