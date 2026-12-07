"""收起野餐，回到野外：按 Y 直到出确认框，按 A 直到回到野外。"""

import logging

from control_switch.actions import press_until
from control_switch.games.sv import verify
from control_switch.games.sv.session import SvSession


def close_picnic(sw: SvSession) -> None:
    """收起野餐，回到野外：按 Y 直到出确认框，按 A 直到回到野外。"""
    config = sw.config
    logging.info("收起野餐")
    timeout = 25.0
    press_until(
        sw,
        lambda: sw.controller.click("Y", 0),
        lambda s: verify.is_prompt(s, config),
        "结束野餐的确认",
        timeout=timeout,
    )
    press_until(
        sw,
        lambda: sw.controller.click("A", 0),
        lambda s: verify.is_overworld(s, config),
        "回到野外",
        timeout=timeout,
    )
