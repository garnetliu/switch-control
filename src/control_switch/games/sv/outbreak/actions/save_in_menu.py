import logging
import time

from control_switch.flow import press_until, wait_until
from control_switch.games.sv import verify
from control_switch.games.sv.outbreak.blocks import OVERWORLD

from ..session import OutbreakSession


def save_in_menu(sw: OutbreakSession) -> None:
    """主菜单开着时存档，存档块一变成新的就返回，不等「存好了」的对话。

    主菜单按 R 出存档的确认框，按 A 之后大约 0.5 秒内存里的存档块就是新的了，「存好了」的对话要 2.5 秒才出来
    （真机上量的）。返回时那句对话还没出来或者还开着，后面用 close_save_dialog 关掉。
    """
    config = sw.config
    # 身边的宝可梦那一块开头的一段，存档之后会变
    size = 0x400
    before = sw.blocks.read_raw(OVERWORLD, size)
    press_until(
        sw,
        lambda: sw.click("R", 0),
        lambda s: verify.is_prompt(s, config),
        "存档的确认框",
        interval=1.0,
    )
    sw.click("A", 0)
    deadline = time.monotonic() + config.save_timeout
    while sw.blocks.read_raw(OVERWORLD, size) == before:
        if time.monotonic() >= deadline:
            # 身边的宝可梦和上次存档时完全一样，这一块就不会变
            logging.info(f"按了「是」{config.save_timeout} 秒，存档块没有变")
            return


def close_save_dialog(sw: OutbreakSession) -> None:
    """等「存好了」的对话出来，按 B 关掉，回到主菜单。"""
    config = sw.config
    wait_until(sw, lambda s: verify.is_dialog(s, config), "存好了的对话", timeout=30.0)
    press_until(
        sw,
        lambda: sw.click("B", 0),
        lambda s: verify.is_main_menu(s, config),
        "关掉存好了的对话回到主菜单",
        interval=1.0,
    )
