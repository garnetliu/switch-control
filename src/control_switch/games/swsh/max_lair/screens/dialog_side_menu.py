"""DialogSideMenu：对话框右上方的菜单。"""

from control_switch.clients import Screenshot
from control_switch.games.swsh.screens import DialogMenu
from control_switch.types import Rect


class DialogSideMenu(DialogMenu):
    """对话框右上方有没有菜单，不管箭头在哪一项。有几项（ITEMS）由具体的菜单写，是哪个菜单由它们读字。

    最下面一项的位置都一样，项数多的往上加。
    """

    # 最下面一项找箭头的框、写字的框
    BOTTOM_ARROW: Rect = ((844 / 1280, 503 / 720), (895 / 1280, 549 / 720))
    BOTTOM_TEXT: Rect = ((886 / 1280, 508 / 720), (1043 / 1280, 544 / 720))
    ROW_HEIGHT = 40 / 720
    # 最下面一项右边的白边，不管选没选中都是白的；有这一项的 1.0，没有的不到 0.3
    BOTTOM_EDGE: Rect = ((1048 / 1280, 510 / 720), (1055 / 1280, 542 / 720))
    MIN_WHITE = 0.9

    def _check(self, screenshot: Screenshot) -> bool:
        return self._has_menu(screenshot)

    def _has_menu(self, screenshot: Screenshot) -> bool:
        """有菜单：有一项找得到箭头，项数也对得上。"""
        return self._selected(screenshot) is not None and self._items_match(self._count(screenshot))

    def _items_match(self, count: int) -> bool:
        """数出来 count 项，是不是这个菜单的项数。"""
        return count == self.ITEMS

    def _count(self, screenshot: Screenshot) -> int:
        """一共几项：从最下面往上数，有白边的才是。最多数到比 ITEMS 多一项，够看出项数对不对。"""
        count = 0
        while count <= self.ITEMS:
            edge = self._row(self.BOTTOM_EDGE, -count)
            white = screenshot.color_ratio(edge, (0, 0, 230), (180, 40, 255), label="菜单的白边")
            if white < self.MIN_WHITE:
                break
            count += 1
        return count

    def _arrow_areas(self) -> tuple[Rect, ...]:
        return tuple(self._item_area(self.BOTTOM_ARROW, item) for item in range(self.ITEMS))

    def _text_area(self, item: int) -> Rect:
        return self._item_area(self.BOTTOM_TEXT, item)

    def _item_area(self, bottom: Rect, item: int) -> Rect:
        """最下面一项的框 bottom 移到第 item 项。"""
        return self._row(bottom, item - (self.ITEMS - 1))
