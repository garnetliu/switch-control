"""BagPocket：包包打开着的口袋。"""

from control_switch.clients import Screenshot
from control_switch.screens import Screen
from control_switch.types import Rect


class BagPocket(Screen):
    """包包左上角的口袋名是 name；name 是 None 时只要读到口袋名就算（包包打开了）。"""

    TITLE: Rect = ((0.035, 0.085), (0.16, 0.14))
    # 按左右换口袋有一小段动画，隔 1 秒才补按
    interval = 1.0

    def __init__(self, name: str | None = None):
        super().__init__()
        self.name = name
        self.description = "包包" if name is None else f"包包的「{name}」口袋"

    def _check(self, screenshot: Screenshot) -> bool:
        title = screenshot.read_text(self.TITLE, label="包包口袋名")
        return bool(title) if self.name is None else title == self.name
