import logging
import time

from control_switch.actions import press_until, wait_until
from control_switch.games.sv import verify as sv_verify

from ..session import IncubatorSession


def fly_to_gate(sw: IncubatorSession) -> None:
    """飞到零区闸口：人就在零区，按 Y 直到打开地图，一直按 A（飞翔、是）直到画面变黑，再等回到野外。"""
    config = sw.config
    # 地图画面：左上角有「地图」两个字
    press_until(
        sw,
        lambda: sw.controller.click("Y", 0),
        lambda s: s.has_text(((0.17, 0.12), (0.25, 0.18)), "地图", label="地图画面"),
        "地图",
    )
    press_until(sw, lambda: sw.controller.click("A", 0), lambda s: s.is_black(), "飞走的黑屏")
    wait_until(sw, lambda s: sv_verify.is_overworld(s, config), "飞到零区闸口", timeout=30.0)
    # 刚认出野外画面时人还动不了，马上按键会被吃掉
    time.sleep(1)
    logging.info("飞到了零区闸口")
