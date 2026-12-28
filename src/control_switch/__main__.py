"""命令行入口：control-switch take <脚本> <名字>、run <名字>。

take 在 runs/<脚本>/<名字>/ 下建一次运行；run 按名字找到这次运行，建它的脚本（Script），调 run()。
"""

import sys
from pathlib import Path
from typing import Any

from control_switch.clients import (
    CancelledError,
    DeviceOpenError,
    EnvError,
    LogWindow,
    MachineBusyError,
    RunFileError,
    ScreenError,
    SwitchesError,
)
from control_switch.config import RUN_FILE, RUNS_ROOT
from control_switch.games import (
    IncubatorScript,
    MaxLairScript,
    OutbreakScript,
    RegiScript,
    RestartGameScript,
    Script,
)

# 脚本名 → 这个脚本
_SCRIPTS: dict[str, type[Script[Any, Any]]] = {
    RestartGameScript.NAME: RestartGameScript,
    OutbreakScript.NAME: OutbreakScript,
    IncubatorScript.NAME: IncubatorScript,
    MaxLairScript.NAME: MaxLairScript,
    RegiScript.NAME: RegiScript,
}


def _script_class(name: str) -> type[Script[Any, Any]]:
    """脚本名对应的 Script。没有这个脚本时打印报错退出。"""
    if name not in _SCRIPTS:
        raise SystemExit(f"没有「{name}」这个脚本，有：{'、'.join(_SCRIPTS)}")
    return _SCRIPTS[name]


def _run_files(name: str) -> list[Path]:
    """名字是 name 的运行的 main.toml，按路径排好。"""
    return sorted(RUNS_ROOT.glob(f"*/{name}/{RUN_FILE}"))


def _take(script: str, name: str) -> None:
    """建一次运行 runs/<脚本>/<名字>/。没有这个脚本、名字已经在用（任何脚本下）时打印报错退出。"""
    script_class = _script_class(script)
    if existing := _run_files(name):
        raise SystemExit(f"「{name}」这个名字已经在用：{existing[0].parent}")
    directory = RUNS_ROOT / script / name
    script_class.take(directory)
    print(f"建好了 {directory / RUN_FILE}，填好之后 make start name={name}")


def _run(name: str) -> None:
    """找到名字是 name 的这次运行，建它的脚本（同时建 Session、读 main.toml），调 run()。

    没有这次运行、或者好几个脚本下都有，以及 clients.errors 里的全部错误（脚本自己没接住的）：
    打印报错，以 1 退出，不打印 traceback；建 Script 时收到 Ctrl+C，以 130 退出，也不打印 traceback。
    """
    run_files = _run_files(name)
    if not run_files:
        raise SystemExit(f"没有「{name}」这次运行，先建：make take script=<脚本> name={name}")
    directory = run_files[0].parent
    script_class = _script_class(directory.parent.name)
    # 转进 tmux 里跑，主程序和每台机器的日志在同一个终端里分格子看；已经在里面、没装 tmux 时照常往下跑
    LogWindow.run_inside(name, [sys.executable, "-m", "control_switch", "run", name])
    try:
        script_class(directory=directory).run()
    except (
        RunFileError,
        SwitchesError,
        MachineBusyError,
        DeviceOpenError,
        EnvError,
        CancelledError,
        ScreenError,
    ) as error:
        raise SystemExit(str(error)) from None
    except KeyboardInterrupt:
        # 建 Script（读 main.toml）时被打断，这时还没有打开设备
        raise SystemExit(130) from None


def main(argv: list[str] | None = None) -> None:
    args = sys.argv[1:] if argv is None else argv
    match args:
        case ["take", script, name]:
            _take(script, name)
        case ["run", name]:
            _run(name)
        case _:
            print(f"用法：control-switch take 脚本 名字 | run 名字\n脚本有：{'、'.join(_SCRIPTS)}")
            raise SystemExit(2)


if __name__ == "__main__":
    main()
