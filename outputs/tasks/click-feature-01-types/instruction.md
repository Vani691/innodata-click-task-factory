## Goal
Create a new public parameter type `RegexParamType` in **src/click/types.py** that validates a string against a regular expression pattern.

## Requirements
- The class must inherit from `StringParamType`.
- Constructor signature: `def __init__(self, pattern: str, flags: int = 0) -> None`.
- Store the compiled regex (`re.compile(pattern, flags)`).
- The `name` attribute should be set to `"regex"`.
- Implement `convert(self, value, param, ctx)` to first convert the input to a string using the parent implementation, then ensure the entire string matches the compiled regex (`fullmatch`). If it does not match, call `self.fail` with a message like `"{value!r} does not match pattern {self.pattern!r}"`.
- Implement `get_metavar(self, param, ctx)` to return the original pattern string.
- Extend `to_info_dict` to include the keys `"pattern"` and `"flags"` in addition to the base info.
- The class must be importable as `from click.types import RegexParamType`.
- No changes to existing behavior of other types.

## Edge Cases
- Empty pattern should still compile (it matches only empty strings).
- Flags such as `re.IGNORECASE` must be respected.
- Non‑string inputs (e.g., bytes) should be handled by the parent `StringParamType` conversion before regex matching.
- If the regex compilation fails, let the exception propagate (this is a developer error, not a user error).

## Constraints
- Do **not** add any new third‑party dependencies.
- Keep the implementation within **src/click/types.py**.
- Use only standard‑library modules (`re`).
- Ensure the new class is documented with a docstring.
- The patch must be a clean `search`/`replace` that adds the class after the existing `StringParamType` definition.
- All tests must define any `@click.command` functions inside the test functions themselves; no top‑level command definitions.
- Tests should cover successful conversion, failure on non‑matching input, case‑insensitive matching via flags, `get_metavar` output, and the presence of `pattern` and `flags` in `to_info_dict`.

## API Contract
```python
class RegexParamType(StringParamType):
    name = "regex"
    def __init__(self, pattern: str, flags: int = 0) -> None: ...
    def to_info_dict(self) -> ParamTypeInfoDict: ...
    def get_metavar(self, param: Parameter, ctx: Context) -> str | None: ...
    def convert(self, value: Any, param: Parameter | None, ctx: Context | None) -> str: ...
```
- `convert` raises `BadParameter` via `self.fail` when the value does not fully match the pattern.
- `get_metavar` returns the raw pattern string.
- `to_info_dict` returns a dict containing at least `"param_type"`, `"name"`, `"pattern"`, and `"flags"`.

---
