"""命令行入口：control-switch run <游戏/脚本> [机器]、restart <机器>。

run 按名字找到脚本，在这台机器上创建连接，一步一步跑。
restart 重启这台机器上的游戏，回到游戏里可以操作为止，极巨大冒险途中重启下次要付极矿石罚款。
"""

import logging
import signal
import sys
from collections.abc import Callable, Iterator, Mapping
from contextlib import contextmanager
from pathlib import Path
from typing import Any, TypeVar

from control_switch.actions import check_buttons, check_devices, restart, save_frames
from control_switch.clients import Log
from control_switch.config import BaseConfig
from control_switch.device import DeviceCheckError, SwitchesError, close_devices, create_devices
from control_switch.games.registry import check_script, load_script
from control_switch.session import Session

T = TypeVar("T")


def _or_exit(action: Callable[[], T]) -> T:
    """跑一步启动阶段的事（创建设备、启动检查），返回它的结果。

    连不上、机器配置写错、检查没通过时把报错写进日志，以非 0 退出，不打印 traceback。
    """
    try:
        return action()
    except (DeviceCheckError, SwitchesError) as error:
        logging.error(str(error))
        sys.exit(1)


@contextmanager
def _errors_logged() -> Iterator[None]:
    """日志开了之后的事都放在这里面跑：没处理的错误连 traceback 写进日志（main.log）再抛出。"""
    try:
        yield
    except Exception:
        logging.exception("程序出错")
        raise


def _log_directory(name: str, switch: str) -> Path:
    """这台机器跑这个脚本的目录：runs/logs/脚本名/机器名。日志和脚本存的东西都在它下面。"""
    return BaseConfig.logs_root / name / switch


def run(name: str, switch: str) -> None:
    """在 switch 这台机器上跑脚本：从脚本的起点开始一步一步跑，每一步返回下一步的名字。"""
    # 名字不对就不往下走，这时还没有日志，只打印在终端
    check_script(name)
    # 最先开日志：按脚本名和机器名建好这次运行的文件夹，之后的日志（包括导入脚本、创建设备出的错）都写进 main.log。
    # 挂在 sw.log 上是给脚本用的：每一轮换文件是脚本自己的事
    log = Log(_log_directory(name, switch))
    log.start()
    with _errors_logged():
        script = load_script(name)
        devices = _or_exit(lambda: create_devices(switch))
        try:
            _or_exit(lambda: check_devices(devices, script.REQUIRES, script.TITLE_IDS))
            sw = script.SESSION(switch, devices, log)
            _or_exit(lambda: check_buttons(sw))
            _run_steps(sw, script.STEPS)
        finally:
            close_devices(devices)


def _run_steps(sw: Session, steps: Mapping[str, Callable[[Any], str]]) -> None:
    """从 Session.FIRST_STEP 开始一步一步跑，每一步返回下一步的名字，不在 steps 里就停。停了之后日志写回 main.log；出错时存截图、发通知再抛出（traceback 由 _errors_logged 写进日志）。"""
    if Session.FIRST_STEP not in steps:
        raise SystemExit(f"脚本的 STEPS 里没有起点「{Session.FIRST_STEP}」")
    step = Session.FIRST_STEP
    try:
        while step in steps:
            # 记下现在是哪一步，截图时会带上
            sw.step = step
            step = steps[step](sw)
    except Exception as error:
        # 步骤停了，之后的日志写回 main.log；报错的 traceback 由 _errors_logged 写
        sw.log.to_main()
        logging.error(f"步骤 {step} 出错")
        # 截图平时只在内存里，出错了才把这一局的都写进日志目录，最后一张跟着通知一起发
        paths = save_frames(sw)
        sw.notifier.send_everyone(
            f"程序出错：{type(error).__name__}: {error}\n步骤：{step}", files=paths[-1:]
        )
        raise
    # 步骤跑完了，之后的日志写回 main.log
    sw.log.to_main()


def restart_game(switch: str) -> None:
    """重启这台机器上的游戏，回到游戏里可以操作为止。只用取图和按键，不看是哪个游戏。"""
    log = Log(_log_directory("restart", switch))
    log.start_single()
    with _errors_logged():
        devices = _or_exit(lambda: create_devices(switch))
        try:
            # 重启只用取图和按键，不要求读内存；游戏可能已经崩了，不检查游戏
            _or_exit(lambda: check_devices(devices, frozenset(), None))
            sw = Session(Session.CONFIG(), switch, devices, log)
            restart(sw)
        finally:
            close_devices(devices)


def _exit_on_signal(signum: int, _frame: object) -> None:
    """收到终止信号时走正常退出流程，让 finally 把设备关掉（USB 要复位，不然下次连不上）。"""
    raise SystemExit(128 + signum)


def main(argv: list[str] | None = None) -> None:
    args = sys.argv[1:] if argv is None else argv
    # 命令名：(执行的函数, 要几个参数)
    commands: dict[str, tuple[Callable[..., None], int]] = {
        "run": (run, 2),
        "restart": (restart_game, 1),
    }
    if not args or args[0] not in commands or len(args) - 1 != commands[args[0]][1]:
        print(
            "用法：control-switch run 游戏/脚本 机器 | restart 机器\n"
            "例如 control-switch run sv/incubator lite、control-switch restart living，"
            "机器是 switches.toml 里 [switch.名字] 的名字"
        )
        raise SystemExit(2)
    # SIGKILL 拦不住；SIGTERM、SIGHUP 转成正常退出，设备在 finally 里关掉
    for sig in (signal.SIGTERM, signal.SIGHUP):
        signal.signal(sig, _exit_on_signal)
    commands[args[0]][0](*args[1:])


if __name__ == "__main__":
    main()
