"""命令行入口：control-switch run <游戏/脚本> [机器]、restart <机器>。

run 按名字找到脚本，在这台机器上创建连接，一步一步跑。
restart 重启这台机器上的游戏，回到游戏里可以操作为止，极巨大冒险途中重启下次要付极矿石罚款。
"""

import logging
import signal
import sys
from collections.abc import Callable, Collection, Mapping
from typing import Any

from control_switch.actions import restart, save_frames
from control_switch.actions.check_buttons import check_buttons
from control_switch.clients.log import Log
from control_switch.config import BaseConfig
from control_switch.device import (
    DeviceCheckError,
    Devices,
    check_devices,
    close_devices,
    create_devices,
)
from control_switch.games.registry import load_script
from control_switch.session import Session


def _create_devices(switch: str, requires: Collection[str]) -> Devices:
    """创建设备，连不上、配置不对或者缺脚本要的设备时打印报错退出，不打印 traceback。

    src/control_switch/switches.toml 写错抛的 SwitchesError 是 ValueError，也在这里接住。
    """
    try:
        return create_devices(switch, requires)
    except (DeviceCheckError, ValueError, NotImplementedError) as error:
        sys.exit(str(error))


def _check(action: Callable[[], None]) -> None:
    """跑一项启动检查，没通过时打印报错退出。"""
    try:
        action()
    except DeviceCheckError as error:
        sys.exit(str(error))


def run(name: str, switch: str) -> None:
    """在 switch 这台机器上跑脚本：从脚本的起点开始一步一步跑，每一步返回下一步的名字。"""
    script = load_script(name)
    # 一开始就开日志：创建设备、检查设备的日志也写进 main.log，之后挂在 sw.log 上用
    log = Log(script.SESSION.CONFIG.log_dir, switch)
    log.start()
    devices = _create_devices(switch, script.REQUIRES)
    try:
        _check(lambda: check_devices(devices, script.REQUIRES, script.TITLE_IDS))
        sw = script.SESSION(switch, devices, log)
        _check(lambda: check_buttons(sw))
        _run_steps(sw, script.STEPS)
    finally:
        close_devices(devices)


def _run_steps(sw: Session, steps: Mapping[str, Callable[[Any], str]]) -> None:
    """从 Session.FIRST_STEP 开始一步一步跑，每一步返回下一步的名字，不在 steps 里就停。出错时存截图、发通知再抛出。"""
    if Session.FIRST_STEP not in steps:
        raise SystemExit(f"脚本的 STEPS 里没有起点「{Session.FIRST_STEP}」")
    step = Session.FIRST_STEP
    try:
        while step in steps:
            # 记下现在是哪一步，截图时会带上
            sw.step = step
            step = steps[step](sw)
    except Exception as error:
        logging.exception(f"程序出错，步骤 {step}")
        # 截图平时只在内存里，出错了才把这一局的都写进日志目录，最后一张跟着通知一起发
        paths = save_frames(sw)
        sw.notifier.send_everyone(
            f"程序出错：{type(error).__name__}: {error}\n步骤：{step}", files=paths[-1:]
        )
        raise


def restart_game(switch: str) -> None:
    """重启这台机器上的游戏，回到游戏里可以操作为止。只用取图和按键，不看是哪个游戏。"""
    log = Log(BaseConfig.log_dir, switch)
    log.start_single("restart")
    requires = frozenset({"screen", "controller"})
    devices = _create_devices(switch, requires)
    try:
        # 重启时游戏可能已经崩了，不检查游戏
        _check(lambda: check_devices(devices, requires, None))
        sw = Session(BaseConfig(), switch, devices, log)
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
            "机器是 src/control_switch/switches.toml 里 [switch.名字] 的名字"
        )
        raise SystemExit(2)
    # SIGKILL 拦不住；SIGTERM、SIGHUP 转成正常退出，设备在 finally 里关掉
    for sig in (signal.SIGTERM, signal.SIGHUP):
        signal.signal(sig, _exit_on_signal)
    commands[args[0]][0](*args[1:])


if __name__ == "__main__":
    main()
