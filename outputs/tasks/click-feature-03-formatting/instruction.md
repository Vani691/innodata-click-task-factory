# Goal
Implement an optional underline feature for `HelpFormatter.section` that allows callers to render a line of repeated characters directly under the heading.

## Requirements
- Extend the public `HelpFormatter.section` context manager to accept a new optional keyword argument `underline: str | None = None`.
- If `underline` is provided, it must be a **single character** string. Otherwise raise `ValueError` with a clear message.
- When `underline` is given, after writing the heading (which ends with a colon and newline), write a line consisting of the underline character repeated `len(name)` times, followed by a newline. The underline line should respect the current indentation level (i.e., be indented the same as the heading).
- The default behavior (no underline) must remain unchanged.
- Preserve existing functionality: the context manager still writes a paragraph break, the heading, and then increases indentation for the block, restoring indentation on exit.
- Ensure the new parameter is part of the public API and documented in the method docstring.

## API Contract
```python
class HelpFormatter:
    @contextmanager
    def section(self, name: str, *, underline: str | None = None) -> Generator[None, None, None]:
        """Write a paragraph break, a heading, an optional underline, and increase
        indentation for the duration of the context.

        :param name: The heading text (written with a trailing colon).
        :param underline: Optional single‑character string used to underline the
            heading. If ``None`` (default) no underline is written.
        :raises ValueError: If ``underline`` is not ``None`` and its length is not
            exactly one.
        """
        ...
```

## Edge Cases
- `underline=''` (empty string) should be treated as ``None`` – no underline is written.
- Any string longer than one character must raise `ValueError`.
- The underline line must be aligned with the heading, respecting the current indentation.
- The method must remain a context manager that correctly restores indentation even if an exception occurs inside the block.

## Constraints
- Do **not** modify any other public API.
- Do **not** change default help output when `underline` is omitted.
- Use only the existing imports; no new third‑party dependencies.
- Keep the implementation backward compatible with Click 8.5.1.
