"""在主菜单里存档，存档块一变成新的就返回。"""

import logging
import time

from control_switch.actions import capture, press_until
from control_switch.games.sv import verify

from ..keys import OVERWORLD
from ..session import OutbreakSession


def save_in_menu(sw: OutbreakSession) -> None:
    """主菜单开着时存档，存档块一变成新的就返回，不等「存好了」的对话。

    主菜单按 R 出存档的确认框，按 A 之后大约 0.5 秒内存里的存档块就是新的了，「存好了」的对话要 2.5 秒才出来
    （真机上量的）。按 A 那一下被吞了（隔 1 秒看确认框还在）就再按。
    返回时那句对话还没出来或者还开着，后面用 close_save_dialog 关掉。
    """
    config = sw.config
    # 身边的宝可梦那一块开头的一段，存档之后会变；按了 A 之后隔几秒看一次确认框还在不在
    size = 0x400
    recheck = 1.0
    before = sw.blocks.read_raw(OVERWORLD, size)
    press_until(
        sw,
        lambda: sw.controller.click("R", 0),
        lambda s: verify.is_prompt(s, config),
        "存档的确认框",
        interval=1.0,
    )
    sw.controller.click("A", 0)
    deadline = time.monotonic() + config.save_timeout
    check_at = time.monotonic() + recheck
    while sw.blocks.read_raw(OVERWORLD, size) == before:
        now = time.monotonic()
        if now >= deadline:
            # 身边的宝可梦和上次存档时完全一样，这一块就不会变
            logging.info(f"按了「是」{config.save_timeout} 秒，存档块没有变")
            return
        if now >= check_at:
            if verify.is_prompt(capture(sw, "确认框还在吗"), config):
                logging.info("确认框还在，按「是」那一下被吞了，再按一次")
                sw.controller.click("A", 0)
            check_at = now + recheck
        time.sleep(config.capture_interval)
