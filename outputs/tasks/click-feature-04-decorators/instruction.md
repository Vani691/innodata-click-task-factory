## Goal
Create a new public API in **src/click/decorators.py** that allows developers to register a reusable collection of ``click.option`` decorators under a name and later apply that collection to a command via a decorator.

## Requirements
1. Add a module‑level dictionary ``_OPTION_PRESETS`` that maps a string name to a list of callables (the option decorators).
2. Implement a function ``option_preset(name: str, *decorators) -> None`` that registers a preset.
   - Raises ``ValueError`` if the name is already registered.
   - Stores the decorators in the order they are provided.
3. Implement a function ``apply_option_preset(name: str) -> Callable`` that returns a decorator.
   - When the returned decorator is applied to a function, it sequentially applies each stored option decorator to the function and returns the final wrapped function.
   - Raises ``KeyError`` if the preset name does not exist.
4. Both functions must be exported from the module (they are defined at top level).
5. Add comprehensive docstrings, type hints, and keep the implementation backwards compatible with existing Click behaviour.
6. Do **not** modify any existing functionality other than inserting the new code.
7. Ensure the new code lives before the existing ``CmdType`` definition so that the rest of the file can use the new symbols if needed.

## API Contract
- **module**: `click.decorators`
- **functions**:
  - `option_preset(name: str, *decorators: Callable[[Any], Any]) -> None`
    - Registers a preset.
    - Parameters:
      - ``name`` – identifier for the preset.
      - ``decorators`` – one or more callables (typically the result of ``click.option``) that will be applied later.
    - Errors:
      - ``ValueError`` if ``name`` already exists.
  - `apply_option_preset(name: str) -> Callable[[Any], Any]`
    - Returns a decorator that applies the previously registered preset.
    - Parameters:
      - ``name`` – name of a registered preset.
    - Returns:
      - A decorator that can be stacked on a ``@click.command`` function.
    - Errors:
      - ``KeyError`` if ``name`` is unknown.

## Edge Cases
- Registering a preset with zero decorators should be allowed (no‑op when applied).
- Applying a preset that does not exist must raise ``KeyError`` at decorator creation time.
- Registering the same name twice must raise ``ValueError``.
- Presets must preserve the order of the provided option decorators.

## Constraints
- Do not introduce external dependencies.
- Use only standard library and existing Click imports.
- Keep the change limited to **src/click/decorators.py**.
- Ensure the new symbols are part of the public API (they are defined at module top level).
- Write 4‑6 deterministic pytest tests in a new file **test_feature_decorators.py** that cover normal usage, duplicate registration, unknown preset, empty preset, and combining multiple presets.
- All test functions must define any ``@click.command`` functions inside the test body.
- Use ``click.testing.CliRunner`` to invoke commands.
- Do not reference the new symbols at module import time in the test file; import them inside each test function.
