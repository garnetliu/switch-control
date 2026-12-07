"""命令行入口：control-switch run <游戏/脚本> [机器]、restart <机器>。

run 按名字找到脚本，在这台机器上创建连接，一步一步跑。
restart 重启这台机器上的游戏，回到游戏里可以操作为止，极巨大冒险途中重启下次要付极矿石罚款。
"""

import logging
import sys
from collections.abc import Callable, Collection

from control_switch.actions import restart, save_frames
from control_switch.actions.check_controller_reaches_screen import check_controller_reaches_screen
from control_switch.clients.log import init_console, init_log
from control_switch.config import BaseConfig
from control_switch.device import (
    DeviceCheckError,
    Devices,
    check_devices,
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
    init_console()
    script = load_script(name)
    devices = _create_devices(switch, script.REQUIRES)
    _check(lambda: check_devices(devices, script.REQUIRES, script.TITLE_IDS))
    sw = script.SESSION(switch, devices)
    init_log(sw.config.log_dir, sw.switch, "start")
    _check(lambda: check_controller_reaches_screen(sw))
    step = script.START
    try:
        while step in script.STEPS:
            # 记下现在是哪一步，截图时会带上
            sw.step = step
            step = script.STEPS[step](sw)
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
    init_console()
    requires = frozenset({"screen", "controller"})
    devices = _create_devices(switch, requires)
    # 重启时游戏可能已经崩了，不检查游戏
    _check(lambda: check_devices(devices, requires, None))
    sw = Session(BaseConfig(), switch, devices)
    init_log(sw.config.log_dir, sw.switch, "restart")
    try:
        restart(sw)
    finally:
        sw.close()


def main(argv: list[str] | None = None) -> None:
    args = sys.argv[1:] if argv is None else argv
    commands = {"run": run, "restart": restart_game}
    counts = {"run": 3, "restart": 2}
    if not args or args[0] not in commands or len(args) != counts[args[0]]:
        print(
            "用法：control-switch run 游戏/脚本 机器 | restart 机器\n"
            "例如 control-switch run sv/incubator lite、control-switch restart living，"
            "机器是 src/control_switch/switches.toml 里 [switch.名字] 的名字"
        )
        raise SystemExit(2)
    commands[args[0]](*args[1:])


if __name__ == "__main__":
    main()
