"""LobbyReady：至少有几个人准备好了。"""

from control_switch.clients import Screenshot
from control_switch.types import Rect

from .lobby import Lobby


class LobbyReady(Lobby):
    """队伍名单里至少有 players 个人左边打了绿色的勾。"""

    # 倒计时一共 3 分钟，要在走完之前开始
    timeout = 100.0
    # 名单第 1 行的勾，和每行隔多高
    FIRST_CHECK: Rect = ((858 / 1280, 242 / 720), (900 / 1280, 282 / 720))
    ROW_HEIGHT = 56 / 720
    ROWS = 4
    # 有勾的 0.7，没有的 0
    MIN_GREEN = 0.4

    def __init__(self, players: int) -> None:
        super().__init__()
        self._players = players
        self.description = f"有 {players} 个人准备好了"

    def _check(self, screenshot: Screenshot) -> bool:
        return self._ready(screenshot) >= self._players and super()._check(screenshot)

    def ready(self) -> int:
        """有几个人准备好了。"""
        return self._ready(self.screenshot)

    def _ready(self, screenshot: Screenshot) -> int:
        """screenshot 上有几个勾。"""
        (left, top), (right, bottom) = self.FIRST_CHECK
        rows = [
            ((left, top + self.ROW_HEIGHT * row), (right, bottom + self.ROW_HEIGHT * row))
            for row in range(self.ROWS)
        ]
        return sum(
            screenshot.color_ratio(row, (40, 120, 120), (85, 255, 255), label="准备好的勾")
            >= self.MIN_GREEN
            for row in rows
        )
