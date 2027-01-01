import sys

import pytest

from hookframe.cli import main
from hookframe.ffmpeg_util import run


def test_probe_reports_missing_input(tmp_path, capsys):
    with pytest.raises(SystemExit) as exc:
        main(["probe", str(tmp_path / "missing.mp4")])

    assert exc.value.code == 1
    error = capsys.readouterr().err
    assert "missing.mp4" in error
    assert "No such file or directory" in error
    assert "-show_entries" not in error


def test_run_reports_only_the_stderr_tail():
    script = """
import sys
print("header", file=sys.stderr)
for i in range(10):
    print(i, file=sys.stderr)
sys.exit(2)
"""
    with pytest.raises(RuntimeError) as exc:
        run([sys.executable, "-c", script])

    assert "header" not in str(exc.value)
    assert str(exc.value).endswith("8\n9")


def test_run_reports_exit_code_without_stderr():
    with pytest.raises(RuntimeError, match="exited with code 2$"):
        run([sys.executable, "-c", "import sys; sys.exit(2)"])


def test_run_without_check_returns_failure():
    result = run([sys.executable, "-c", "import sys; sys.exit(2)"], check=False)
    assert result.returncode == 2
