"""HomeMenuGameRunning：有正在游玩的游戏的 HOME 菜单。"""

from collections.abc import Iterable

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
    # 选中的游戏图标上面的游戏名字，和图标左右居中对齐；左右不碰到旁边那个图标的名字
    GAME_NAME: Rect = ((0.07, 0.19), (0.32, 0.255))

    def _check(self, screenshot: Screenshot) -> bool:
        return (
            super()._check(screenshot)
            and self._match_text(
                screenshot.read_text(self.PLAYING_LABEL, label=self.description), self.PLAYING_TEXTS
            )
            is not None
        )

    def game_name[T: str](self, names: Iterable[T]) -> T | None:
        """正在游玩的游戏是 names 里的哪一个，都不是返回 None；名字读不出抛 ScreenMismatchError。"""
        text = self.screenshot.read_text(self.GAME_NAME, label="游戏名字")
        if not text:
            raise self._unreadable("游戏名字")
        return self._match_text(text, names)
