"""BallChanged：换了一种球。"""

from control_switch.clients import Screenshot

from .ball_menu import BallMenu


class BallChanged(BallMenu):
    """选的球不是 before 了。"""

    description = "换了一种球"
    # 按了这么久都没变，就是只有这一种球
    timeout = 5.0
    # 换一种球平均 0.25 秒
    interval = 0.3

    def __init__(self, before: str):
        """before 是按之前的那种球。"""
        self._before = before

    def _check(self, screenshot: Screenshot) -> bool:
        return super()._check(screenshot) and self._read_ball(screenshot) not in ("", self._before)
