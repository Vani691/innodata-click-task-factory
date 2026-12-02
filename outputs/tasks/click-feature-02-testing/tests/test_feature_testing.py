import pytest

def test_assert_output_contains_success():
    import click
    from click.testing import CliRunner, assert_output_contains

    @click.command()
    def hello():
        click.echo("Hello World")

    runner = CliRunner()
    result = runner.invoke(hello)
    assert_output_contains(result, "Hello", "World")


def test_assert_output_contains_failure():
    import click
    from click.testing import CliRunner, assert_output_contains

    @click.command()
    def hello():
        click.echo("Hi")

    runner = CliRunner()
    result = runner.invoke(hello)
    with pytest.raises(AssertionError) as exc:
        assert_output_contains(result, "Hello")
    assert "Expected output to contain 'Hello'" in str(exc.value)


def test_assert_output_contains_unicode():
    import click
    from click.testing import CliRunner, assert_output_contains

    @click.command()
    def greet():
        click.echo("こんにちは")  # Japanese hello

    runner = CliRunner()
    result = runner.invoke(greet)
    assert_output_contains(result, "こんにちは")


def test_assert_output_contains_multiple_calls():
    import click
    from click.testing import CliRunner, assert_output_contains

    @click.command()
    def multi():
        click.echo("line1")
        click.echo("line2")

    runner = CliRunner()
    result = runner.invoke(multi)
    assert_output_contains(result, "line1", "line2")
