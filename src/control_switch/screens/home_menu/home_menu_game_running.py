"""HomeMenuGameRunning：有正在游玩的游戏的 HOME 菜单。"""

from control_switch.clients import Screenshot
from control_switch.types import Rect

from .home_menu import HomeMenu


class HomeMenuGameRunning(HomeMenu):
    """有正在游玩的游戏的 HOME 菜单：是 HOME 菜单，选中的游戏图标带着「正在游玩」的标签。"""

    description = "有正在游玩的游戏的 HOME 菜单"

    # 选中的游戏图标上「正在游玩」的标签
    PLAYING_LABEL: Rect = ((0.12, 0.54), (0.29, 0.63))
    # 游戏图标下面的字：这个位置会出现的字，遇到新的直接加进来
    PLAYING_TEXTS = ("正在游玩",)

    def _check(self, screenshot: Screenshot) -> bool:
        return (
            super()._check(screenshot)
            and self._match_text(
                screenshot.read_text(self.PLAYING_LABEL, label=self.description), self.PLAYING_TEXTS
            )
            is not None
        )
