from control_switch.actions import capture, press_until, read_stable

from .. import verify
from ..session import IncubatorSession


def read_ability(sw: IncubatorSession) -> str:
    """读光标所在格子里宝可梦的特性：面板不在能力页就按 PLUS 切过去。蛋没有能力页，不能拿来读蛋。"""
    if not verify.is_stats_page(capture(sw, "面板的特性")):
        press_until(
            sw, lambda: sw.controller.click("PLUS", 0), verify.is_stats_page, "面板的能力页"
        )
    return read_stable(sw, lambda image: verify.panel_ability(image) or None, "面板的特性")
