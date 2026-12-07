"""存好了之后关掉「存好了」的对话，回到主菜单。"""

from control_switch.actions import press_until, wait_until
from control_switch.games.sv import verify

from ..session import OutbreakSession


def close_save_dialog(sw: OutbreakSession) -> None:
    """等「存好了」的对话出来，按 B 关掉，回到主菜单。等了 30 秒对话还没出来抛 TimeoutError。"""
    config = sw.config
    wait_until(sw, lambda s: verify.is_dialog(s, config), "存好了的对话", timeout=30.0)
    press_until(
        sw,
        lambda: sw.controller.click("B", 0),
        lambda s: verify.is_main_menu(s, config),
        "关掉存好了的对话回到主菜单",
        interval=1.0,
    )
