"""LobbyGone：离开了组队页面。"""

from control_switch.clients import Screenshot

from .lobby import Lobby


class LobbyGone(Lobby):
    """画面上没有组队页面的标题。"""

    description = "离开组队页面"
    # 组队时要等到倒计时结束，一共 3 分钟
    timeout = 200.0
    interval = 0.5

    def _check(self, screenshot: Screenshot) -> bool:
        return not super()._check(screenshot)
