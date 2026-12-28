"""BallMenuGone：球扔出去了。"""

from control_switch.clients import Screenshot

from .ball_menu import BallMenu


class BallMenuGone(BallMenu):
    """画面上没有选球的菜单。"""

    description = "球扔出去了"
    # 偶尔一张图认不出来不算
    stable_count = 3
    interval = 1.0

    def _check(self, screenshot: Screenshot) -> bool:
        return not super()._check(screenshot)
