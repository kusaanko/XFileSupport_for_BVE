"""再帰検査の結果とデータの分離を確認する / Check recursive scanning and isolation."""

import shutil
from pathlib import Path

from check_x_directory import check_directory


def test_check_directory(tmp_path):
    inputs = Path(__file__).with_name("inputs") / "directx_text"
    nested = tmp_path / "nested"
    nested.mkdir()
    for source, target in [
        ("triangle.x", tmp_path / "triangle.X"),
        ("empty_mesh.x", nested / "empty.x"),
        ("invalid_header.x", nested / "invalid.x"),
    ]:
        shutil.copyfile(inputs / source, target)
    (nested / "ignored.txt").write_text("ignored")
    log_path = tmp_path / "errors.log"
    opened, errors, empty = check_directory(tmp_path, log_path)

    assert set(opened) == {tmp_path / "triangle.X", nested / "empty.x"}
    assert [path for path, _ in errors] == [nested / "invalid.x"]
    assert empty == [nested / "empty.x"]
    assert str(nested / "invalid.x") in log_path.read_text(encoding="utf-8")
    assert errors[0][1] in log_path.read_text(encoding="utf-8")
