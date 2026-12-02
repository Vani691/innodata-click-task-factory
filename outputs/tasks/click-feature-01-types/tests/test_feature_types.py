import re
import pytest
import click
from click.testing import CliRunner
from click.exceptions import BadParameter


def test_regex_param_type_success():
    @click.command()
    @click.option("--code", type=click.types.RegexParamType(r"^A[0-9]{3}$"))
    def cli(code):
        click.echo(f"OK:{code}")

    runner = CliRunner()
    result = runner.invoke(cli, ["--code", "A123"])  # matches pattern
    assert result.exit_code == 0
    assert result.output.strip() == "OK:A123"


def test_regex_param_type_failure():
    @click.command()
    @click.option("--code", type=click.types.RegexParamType(r"^B[0-9]+$"))
    def cli(code):
        click.echo(f"OK:{code}")

    runner = CliRunner()
    result = runner.invoke(cli, ["--code", "A123"])  # does NOT match
    assert result.exit_code != 0
    # Click wraps BadParameter messages; ensure our custom text appears.
    assert "does not match pattern" in result.output
    assert "A123" in result.output


def test_regex_param_type_case_insensitive():
    @click.command()
    @click.option(
        "--word",
        type=click.types.RegexParamType(r"hello", flags=re.IGNORECASE),
    )
    def cli(word):
        click.echo(f"OK:{word}")

    runner = CliRunner()
    result = runner.invoke(cli, ["--word", "HeLLo"])  # matches case‑insensitively
    assert result.exit_code == 0
    assert result.output.strip() == "OK:HeLLo"


def test_regex_param_type_metavar():
    regex_type = click.types.RegexParamType(r"[a-z]+-[0-9]+")
    # ``get_metavar`` is called with a dummy Parameter and Context; we can pass None.
    # The method signature expects Parameter and Context, but they are not used for this type.
    # We'll create minimal stubs.
    class DummyParam:
        pass

    class DummyCtx:
        pass

    metavar = regex_type.get_metavar(DummyParam(), DummyCtx())
    assert metavar == r"[a-z]+-[0-9]+"


def test_regex_param_type_info_dict():
    regex_type = click.types.RegexParamType(r"^X.*Y$", flags=re.DOTALL)
    info = regex_type.to_info_dict()
    # Base keys
    assert info["param_type"] == "Regex"
    assert info["name"] == "regex"
    # New keys
    assert info["pattern"] == r"^X.*Y$"
    assert info["flags"] == re.DOTALL
