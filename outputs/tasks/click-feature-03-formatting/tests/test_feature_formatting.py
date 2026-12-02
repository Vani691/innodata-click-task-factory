import pytest
from click.formatting import HelpFormatter


def test_section_without_underline():
    fmt = HelpFormatter(width=40)
    with fmt.section("Commands"):
        fmt.write_text("test")
    output = fmt.getvalue()
    # Expected: heading line, no underline, indented text.
    assert output == "Commands:\n  test\n"


def test_section_with_underline():
    fmt = HelpFormatter(width=40)
    with fmt.section("Options", underline="-"):
        fmt.write_text("opt")
    output = fmt.getvalue()
    # Underline should be the same length as the heading.
    expected = "Options:\n-------\n  opt\n"
    assert output == expected


def test_section_invalid_underline_raises():
    fmt = HelpFormatter(width=40)
    with pytest.raises(ValueError, match="single character"):
        with fmt.section("Bad", underline="--"):
            fmt.write_text("oops")


def test_section_indent_restored_on_exception():
    fmt = HelpFormatter(width=40)
    try:
        with fmt.section("Errors", underline="*"):
            raise RuntimeError("boom")
    except RuntimeError:
        pass
    # After the exception the formatter should be back to base indentation.
    fmt.write_text("after")
    output = fmt.getvalue()
    # No extra indentation should be present before "after".
    assert output.endswith("after\n")
    # The heading and underline should still be present.
    assert "Errors:" in output and "*****" in output
