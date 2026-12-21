"""MainMenu：主菜单（野外按 X），光标在哪一项都算。"""

from control_switch.clients import Screenshot
from control_switch.screens import Screen
from control_switch.types import Rect

from ...types import MainMenuCursor


class MainMenu(Screen):
    """主菜单：光标停着的那一项底色是黄色，右边面板的标题是「主菜单」。

    只看黄色会把别的画面也当成主菜单（盒子里放生确认的「是」、盒子里光标在队伍栏、选三明治签子），
    所以黄色够了之后还要读标题。
    """

    description = "主菜单"
    timeout = 15.0
    # 按 X 有时过了一秒多才生效，补按的第二下会把菜单又关掉，所以补按前多等一会儿
    interval = 2.0
    # 认到之后还要开着 0.6 秒：刚好在补按前一刻出来的菜单可能马上被补按的那一下关掉
    stable_for = 0.6
    # 光标能停的位置。左边：队伍 6 格，第一格的上边 0.1472，每格隔 0.1167、高 0.1125；最下面坐骑那一格下半截在画面外。
    # 右边：六行，第一行的上边 0.2222，每行隔 0.0742、高 0.0736；
    # 「付费新增内容」只有下面写字的那一条整条是黄色，只框那一条
    LEFT_PLACES: tuple[Rect, ...] = (
        *(
            ((0.0414, 0.1472 + 0.1167 * slot), (0.3125, 0.2597 + 0.1167 * slot))
            for slot in range(6)
        ),
        ((0.0414, 0.8889), (0.3125, 1.0)),
    )
    RIGHT_PLACES: tuple[Rect, ...] = (
        *(((0.693, 0.2222 + 0.0742 * row), (0.9531, 0.2958 + 0.0742 * row)) for row in range(6)),
        ((0.693, 0.8375), (0.9531, 0.8931)),
    )
    CURSOR_PLACES = LEFT_PLACES + RIGHT_PLACES
    # 光标那一项黄色像素占比超过 CURSOR_MIN
    CURSOR_MIN = 0.4
    # 右边面板的标题（过渡中半透明的画面里也读得出来）
    TITLE: Rect = ((0.69, 0.165), (0.77, 0.208))
    # 标题：这个位置会出现的字，遇到新的直接加进来
    TITLE_TEXTS = ("主菜单",)

    def _check(self, screenshot: Screenshot) -> bool:
        return (
            self._cursor(screenshot) is not None
            and self._match_text(
                screenshot.read_text(self.TITLE, label="主菜单标题"), self.TITLE_TEXTS
            )
            is not None
        )

    def cursor(self) -> MainMenuCursor:
        """光标停在哪。"""
        cursor = self._cursor(self.screenshot)
        if cursor is None:
            raise self._unreadable("光标")
        return cursor

    def _cursor(self, screenshot: Screenshot) -> MainMenuCursor | None:
        """CURSOR_PLACES 里黄色占比最高、超过 CURSOR_MIN 的那一格，都不超过是 None。"""
        ratios = [
            screenshot.color_ratio(place, (20, 150, 180), (35, 255, 255), label="主菜单光标")
            for place in self.CURSOR_PLACES
        ]
        index = max(range(len(ratios)), key=ratios.__getitem__)
        if ratios[index] <= self.CURSOR_MIN:
            return None
        left = len(self.LEFT_PLACES)
        if index < left:
            return MainMenuCursor("left", index)
        return MainMenuCursor("right", index - left)
