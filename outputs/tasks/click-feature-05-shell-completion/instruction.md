## New Public API

- **Module**: `click.utils`
- **Function**: `ensure_dir`
- **Signature**: `ensure_dir(path: str) -> None`
- **Parameters**:
  - `path` (str): The directory path to ensure exists. Must be a non‑empty string.
- **Behavior**:
  - If `path` is an empty string, raise `ValueError` with the message `"Path must be a non-empty string"`.
  - Otherwise, create the directory and any missing parent directories using `os.makedirs(path, exist_ok=True)`.
  - The function returns ``None``.
- **Error Types**:
  - `ValueError` – raised when `path` is empty.

The function should be importable via `from click.utils import ensure_dir` and be part of Click's public API.

## Implementation Notes
- Add the function definition directly after the existing `import os` line in `src/click/utils.py`.
- Ensure the implementation follows the described behavior and includes a short docstring.
- No changes to existing functionality or backward compatibility are required.

## Tests
- Verify that calling `ensure_dir` with a valid temporary path creates the directory.
- Verify that calling `ensure_dir` on an already existing directory does not raise.
- Verify that calling `ensure_dir` with an empty string raises `ValueError`.
- Verify that the function returns ``None``.

All tests should import the function from `click.utils` inside each test function.
