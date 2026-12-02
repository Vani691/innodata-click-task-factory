import pytest
from click.testing import CliRunner


def test_option_preset_applies_options():
    import click
    from click.decorators import option_preset, apply_option_preset

    # Register a preset with two options
    option_preset(
        "mypreset",
        click.option("--count", default=1, type=int),
        click.option("--verbose", is_flag=True),
    )

    @click.command()
    @apply_option_preset("mypreset")
    def cli(count, verbose):
        """Echo the received values for testing purposes."""
        click.echo(f"count={count},verbose={verbose}")

    runner = CliRunner()
    result = runner.invoke(cli, ["--count", "3", "--verbose"])
    assert result.exit_code == 0
    assert result.output.strip() == "count=3,verbose=True"


def test_unknown_preset_raises_keyerror():
    import click
    from click.decorators import apply_option_preset

    with pytest.raises(KeyError):
        @click.command()
        @apply_option_preset("nonexistent")
        def cli():
            pass


def test_duplicate_preset_registration_raises_valueerror():
    import click
    from click.decorators import option_preset

    option_preset("dup", click.option("--a"))
    with pytest.raises(ValueError):
        option_preset("dup", click.option("--b"))


def test_empty_preset_is_noop():
    import click
    from click.decorators import option_preset, apply_option_preset

    option_preset("empty")  # no decorators supplied

    @click.command()
    @apply_option_preset("empty")
    def cli():
        click.echo("ok")

    runner = CliRunner()
    result = runner.invoke(cli, [])
    assert result.exit_code == 0
    assert result.output.strip() == "ok"


def test_multiple_presets_combined():
    import click
    from click.decorators import option_preset, apply_option_preset

    option_preset("first", click.option("--foo", default="x"))
    option_preset("second", click.option("--bar", default="y"))

    @click.command()
    @apply_option_preset("first")
    @apply_option_preset("second")
    def cli(foo, bar):
        click.echo(f"foo={foo},bar={bar}")

    runner = CliRunner()
    result = runner.invoke(cli, ["--foo", "A", "--bar", "B"])
    assert result.exit_code == 0
    assert result.output.strip() == "foo=A,bar=B"
