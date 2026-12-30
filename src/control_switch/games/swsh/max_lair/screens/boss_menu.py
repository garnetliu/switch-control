"""BossMenu：研究员问要去找哪个宝可梦时的菜单。"""

from collections.abc import Sequence

from control_switch.clients import Screenshot
from control_switch.games.swsh.screens import DialogMenu, DialogWhite
from control_switch.types import Rect


class BossMenu(DialogWhite, DialogMenu):
    """记下的首领，最后一项是「不指定」。项数会变，最下面一项的位置不变，最多 ITEMS 项。"""

    description = "选首领的菜单"
    ITEMS = 5
    # 装满时的第 0 项。箭头左右晃，实测和研究员的菜单一样宽
    FIRST_ARROW: Rect = ((844 / 1280, 343 / 720), (895 / 1280, 389 / 720))
    FIRST_TEXT: Rect = ((886 / 1280, 348 / 720), (1043 / 1280, 384 / 720))
    ROW_HEIGHT = 40 / 720
    # 每一项右边的白边，不管选没选中都是白的；有这一项的 1.0，没有的不到 0.3
    FIRST_EDGE: Rect = ((1048 / 1280, 350 / 720), (1055 / 1280, 382 / 720))
    MIN_WHITE = 0.9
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
            self._row(self.FIRST_TEXT, row), names, label=f"{self.description}第 {row} 行"
        )
        if name is None:
            text = self._text(self.screenshot, row)
            raise self._unreadable(f"第 {row} 行是哪只神兽，读到的是「{text}」")
        return name

    def _check(self, screenshot: Screenshot) -> bool:
        if not super()._check(screenshot):
            return False
        return (
            self._match_text(self._text(screenshot, self.ITEMS - 1), (self.LAST_TEXT,)) is not None
        )

    def _count(self, screenshot: Screenshot) -> int:
        """一共几项：从最下面往上数，有白边的才是。"""
        count = 0
        for row in reversed(range(self.ITEMS)):
            edge = self._row(self.FIRST_EDGE, row)
            white = screenshot.color_ratio(edge, (0, 0, 230), (180, 40, 255), label="菜单的白边")
            if white < self.MIN_WHITE:
                break
            count += 1
        return count

    def _text(self, screenshot: Screenshot, row: int) -> str:
        return screenshot.read_text(
            self._row(self.FIRST_TEXT, row), label=f"{self.description}第 {row} 行"
        )
