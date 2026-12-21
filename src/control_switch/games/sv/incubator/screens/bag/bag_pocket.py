"""BagPocket：包包打开着的口袋。"""

from control_switch.clients import Screenshot
from control_switch.screens import Screen
from control_switch.types import Rect


class BagPocket(Screen):
    """包包左上角的口袋名是 name；name 是 None 时只要读到口袋名就算（包包打开了）。"""

    TITLE: Rect = ((0.035, 0.085), (0.16, 0.14))
    # 口袋名：这个位置会出现的字，遇到新的直接加进来
    TITLE_TEXTS = ("道具",)
    # 右边选中的那个道具的名字
    ITEM: Rect = ((0.585, 0.495), (0.80, 0.55))
    # 换口袋、换选中的道具都有一小段动画，停稳了再读
    stable_for = 0.4
    # 按左右换口袋有一小段动画，隔 1 秒才补按
    interval = 1.0

    def __init__(self, name: str | None = None):
        super().__init__()
        self.name = name
        self.description = "包包" if name is None else f"包包的「{name}」口袋"

    def item(self) -> str:
        """选中的道具名，读不出抛 ScreenMismatchError。"""
        item = self._item(self.screenshot)
        if not item:
            raise self._unreadable("选中的道具")
        return item

    def _item(self, screenshot: Screenshot) -> str:
        """screenshot 上选中的道具名，读不出是空字符串。"""
        return screenshot.read_text(self.ITEM, label="选中的道具")

    def _check(self, screenshot: Screenshot) -> bool:
        title = screenshot.read_text(self.TITLE, label="包包口袋名")
        return (
            bool(title)
            if self.name is None
            else self._match_text(title, self.TITLE_TEXTS) == self.name
        )
