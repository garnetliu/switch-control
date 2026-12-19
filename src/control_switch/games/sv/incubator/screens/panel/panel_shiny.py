"""PanelShiny：盒子画面右边面板上有没有闪光的星星。"""

from control_switch.clients import Screenshot
from control_switch.screens import ValueScreen
from control_switch.types import Rect


class PanelShiny(ValueScreen[bool]):
    """value 是光标所在的宝可梦是不是闪光：名字栏右边星星那一小块有图案（颜色的标准差超过 SPREAD_MIN）就是。"""

    description = "面板的闪光星星"
    STAR: Rect = ((0.878, 0.081), (0.906, 0.127))
    SPREAD_MIN = 80.0

    def _read(self, screenshot: Screenshot) -> bool:
        return screenshot.color_spread(self.STAR, label="闪光星星") > self.SPREAD_MIN
