import os
import tempfile
import pytest


def test_ensure_dir_creates_directory():
    from click.utils import ensure_dir
    with tempfile.TemporaryDirectory() as tmp:
        new_dir = os.path.join(tmp, "subdir")
        # Directory should not exist yet
        assert not os.path.isdir(new_dir)
        # Call ensure_dir to create it
        result = ensure_dir(new_dir)
        # Function should return None
        assert result is None
        # Directory now exists
        assert os.path.isdir(new_dir)


def test_ensure_dir_idempotent_on_existing_directory():
    from click.utils import ensure_dir
    with tempfile.TemporaryDirectory() as tmp:
        # Directory already exists
        ensure_dir(tmp)  # Should not raise
        # Call again to ensure idempotency
        ensure_dir(tmp)  # Should still not raise
        assert os.path.isdir(tmp)


def test_ensure_dir_raises_on_empty_path():
    from click.utils import ensure_dir
    with pytest.raises(ValueError) as excinfo:
        ensure_dir("")
    assert "Path must be a non-empty string" in str(excinfo.value)


def test_ensure_dir_returns_none():
    from click.utils import ensure_dir
    with tempfile.TemporaryDirectory() as tmp:
        new_dir = os.path.join(tmp, "another")
        result = ensure_dir(new_dir)
        assert result is None
