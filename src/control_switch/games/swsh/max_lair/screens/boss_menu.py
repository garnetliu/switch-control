"""BossMenu：研究员问要去找哪个宝可梦时的菜单。"""

from collections.abc import Sequence

from control_switch.clients import Screenshot
from control_switch.games.swsh.screens import DialogWhite

from .dialog_side_menu import DialogSideMenu


class BossMenu(DialogWhite, DialogSideMenu):
    """记下的首领，最后一项是「不指定」。项数会变，最少 2 项，最多 ITEMS 项。"""

    description = "选首领的菜单"
    ITEMS = 5
    LAST_TEXT = "不指定"
    # 研究员的话要连按 A 按掉，间隔越长越慢。和 SaveMenu、OreCount 一起等，三个要一样
    interval = 0.3

    def items(self) -> int:
        return self._count(self.screenshot)

    def cursor(self) -> int:
        return super().cursor() - (self.ITEMS - self.items())

    def bosses(self, names: Sequence[str]) -> list[str]:
        """从上往下每一项是 names 里的哪一个，不含「不指定」。有一项认不出就抛 ScreenMismatchError。"""
        first = self.ITEMS - self.items()
        return [self._boss(row, names) for row in range(first, self.ITEMS - 1)]

    def _boss(self, row: int, names: Sequence[str]) -> str:
        """第 row 行是 names 里的哪一个。"""
        name = self.screenshot.read_choice(
            self._text_area(row), names, label=f"{self.description}第 {row} 行"
        )
        if name is None:
            text = self._text(self.screenshot, row)
            raise self._unreadable(f"第 {row} 行是哪只神兽，读到的是「{text}」")
        return name

    def _check(self, screenshot: Screenshot) -> bool:
        if not (self._has_menu(screenshot) and self._has_dialog(screenshot)):
            return False
        return (
            self._match_text(self._text(screenshot, self.ITEMS - 1), (self.LAST_TEXT,)) is not None
        )

    def _items_match(self, count: int) -> bool:
        return 2 <= count <= self.ITEMS

    def _text(self, screenshot: Screenshot, row: int) -> str:
        return screenshot.read_text(self._text_area(row), label=f"{self.description}第 {row} 行")
