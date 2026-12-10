from pathlib import Path
from types import SimpleNamespace
import pytest

from backend.agent.tools import (
    ToolContext,
    ToolError,
    edit_source_file,
    grep,
    is_test_file,
    list_files,
    read_file,
    write_test_file,
)


def _ctx(tmp_path: Path, phase: str) -> ToolContext:
    sb = SimpleNamespace(workspace=tmp_path)
    return ToolContext(sandbox=sb, phase=phase)  # type: ignore[arg-type]


def test_path_traversal_blocked(tmp_path: Path):
    ctx = _ctx(tmp_path, "UNDERSTAND")
    with pytest.raises(ToolError, match="escapes"):
        read_file(ctx, "../etc/passwd")


def test_write_test_file_rules(tmp_path: Path):
    # Wrong phase
    with pytest.raises(ToolError, match="REPRODUCE"):
        write_test_file(_ctx(tmp_path, "FIX"), "tests/test_reprofirst_a.py", "def test_a(): pass\n")

    ctx = _ctx(tmp_path, "REPRODUCE")
    # Wrong path
    with pytest.raises(ToolError, match="test_reprofirst"):
        write_test_file(ctx, "tests/test_other.py", "def test_a(): pass\n")

    # Skip/xfail banned
    with pytest.raises(ToolError, match="skip/xfail"):
        write_test_file(ctx, "tests/test_reprofirst_a.py", "import pytest\n@pytest.mark.skip\ndef test_a(): pass\n")

    # Valid write
    msg = write_test_file(ctx, "tests/test_reprofirst_a.py", "def test_a():\n    assert False\n")
    assert "Wrote" in msg
    assert ctx.repro_test_path == "tests/test_reprofirst_a.py"
    assert (tmp_path / "tests/test_reprofirst_a.py").exists()


def test_edit_source_file_blocks_tests_and_enforces_unique_match(tmp_path: Path):
    (tmp_path / "pkg").mkdir()
    (tmp_path / "pkg/mod.py").write_text("x = 1\nx = 1\ny = 2\n")
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests/test_mod.py").write_text("def test_x(): assert True\n")

    ctx = _ctx(tmp_path, "FIX")
    # Test file blocked
    with pytest.raises(ToolError, match="forbidden"):
        edit_source_file(ctx, "tests/test_mod.py", "True", "False")

    # Duplicate match rejected
    with pytest.raises(ToolError, match="matched 2 times"):
        edit_source_file(ctx, "pkg/mod.py", "x = 1", "x = 2")

    # Unique match succeeds
    assert "Edited" in edit_source_file(ctx, "pkg/mod.py", "y = 2", "y = 3")
    assert "y = 3" in (tmp_path / "pkg/mod.py").read_text()
    assert len(ctx.edits) == 1


def test_list_read_grep(tmp_path: Path):
    (tmp_path / "app.py").write_text("def hello():\n    return 'world'\n")
    ctx = _ctx(tmp_path, "LOCATE")
    assert "app.py" in list_files(ctx)
    assert "2:     return 'world'" in read_file(ctx, "app.py", 1, 10)
    assert "app.py:1:def hello():" in grep(ctx, "def hello")
    assert is_test_file("tests/test_foo.py")
    assert is_test_file("conftest.py")
    assert not is_test_file("shopping_cart/cart.py")
