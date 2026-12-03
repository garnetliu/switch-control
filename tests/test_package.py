"""control_switch 包本身能被引用、来源位置正确。"""

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]


def test_import_control_switch_succeeds() -> None:
    """`import control_switch` 不报错。"""
    import control_switch

    assert control_switch is not None


def test_package_file_is_under_repo_src_control_switch() -> None:
    """`control_switch.__file__` 位于仓库的 src/control_switch/ 目录下。"""
    import control_switch

    assert control_switch.__file__ is not None
    package_file = Path(control_switch.__file__).resolve()
    assert package_file.is_relative_to(REPO_ROOT / "src" / "control_switch")


FORBIDDEN = "api/v1/execute"
ALLOWED = {("clients/pkhex.py", '    _LEGACY_SUFFIX = "/api/v1/execute"')}
HINT = "项目里不允许用脚本执行，要用 PKHeX 的新功能请在 docker/pkhex-reader 里加固定接口"


def find_execute_uses(root: Path, allowed: set[tuple[str, str]]) -> list[str]:
    """root 下所有 .py 文件里含 api/v1/execute 的行，返回「文件:行号」；allowed 里（相对路径、行内容）的除外。"""
    found: list[str] = []
    for path in sorted(root.rglob("*.py")):
        relative = path.relative_to(root).as_posix()
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
            if FORBIDDEN in line and (relative, line) not in allowed:
                found.append(f"{path}:{number}")
    return found


def test_src_does_not_use_execute_endpoint() -> None:
    """src/control_switch/ 下的 .py 文件里，除了 clients/pkhex.py 的地址兼容那一处，没有 api/v1/execute。"""
    root = REPO_ROOT / "src" / "control_switch"

    found = find_execute_uses(root, ALLOWED)

    assert not found, f"{HINT}。出现在：{', '.join(found)}"


def test_execute_check_reports_file_and_line(tmp_path: Path) -> None:
    """对着临时目录里含 api/v1/execute 的假文件跑同样的检查：报出这个文件和行号，干净的文件不报。"""
    (tmp_path / "clean.py").write_text("x = 1\n", encoding="utf-8")
    bad = tmp_path / "sub" / "bad.py"
    bad.parent.mkdir()
    bad.write_text("x = 1\n# POST /api/v1/execute\n", encoding="utf-8")

    found = find_execute_uses(tmp_path, set())

    assert found == [f"{bad}:2"]


def test_execute_check_allows_only_listed_line(tmp_path: Path) -> None:
    """allowed 里列出的（文件、行内容）不报；同一个文件里别的行照样报。"""
    legacy = '    _LEGACY_SUFFIX = "/api/v1/execute"'
    target = tmp_path / "clients" / "pkhex.py"
    target.parent.mkdir()
    target.write_text(f"{legacy}\nurl = '/api/v1/execute'\n", encoding="utf-8")

    found = find_execute_uses(tmp_path, {("clients/pkhex.py", legacy)})

    assert found == [f"{target}:2"]
