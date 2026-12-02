## New Public API

**Module**: `click.testing`

**Function**: `assert_output_contains`

```python
def assert_output_contains(result: Result, *expected: str) -> None:
    """Assert that *result*'s output contains all *expected* strings.

    Parameters
    ----------
    result: Result
        The Click testing ``Result`` object returned by ``CliRunner.invoke``.
    *expected: str
        One or more substrings that must be present in ``result.output``.

    Raises
    ------
    AssertionError
        If any of the expected substrings are not found in ``result.output``.
    """
```

- The function reads ``result.output`` (a ``str``) and verifies each provided substring is present.
- If a substring is missing, an ``AssertionError`` is raised with a message like:
  `"Expected output to contain 'foo', but it was not found."`
- The function is exported from ``click.testing`` and can be imported directly:
  ```python
  from click.testing import assert_output_contains
  ```
- No changes to existing behavior; the helper is additive and backwards‑compatible.

## Implementation Details
- Add the function right after the ``ExceptionInfo`` type alias in ``src/click/testing.py``.
- Use a forward reference for the ``Result`` type to avoid circular imports.
- Include a short docstring and type hints.
- No external dependencies are required.

## Tests
- Four deterministic pytest tests are provided in `test_feature_testing.py`.
- Each test defines its own Click command inside the test function, ensuring isolation.
- Tests cover successful containment checks, failure handling, Unicode output, and multiple expected substrings.
- On the unmodified Click baseline the import of `assert_output_contains` will fail, causing the tests to fail (as intended). After applying the patch, all new tests pass and existing Click regression tests remain unaffected.
