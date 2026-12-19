"""BagItem：包包里选中的道具。"""

from control_switch.clients import Screenshot
from control_switch.screens import ValueScreen
from control_switch.types import Rect


class BagItem(ValueScreen[str]):
    """value 是包包右边选中的那个道具的名字。"""

    description = "包包里选中的道具"
    NAME: Rect = ((0.585, 0.495), (0.80, 0.55))

    def _read(self, screenshot: Screenshot) -> str | None:
        return screenshot.read_text(self.NAME, label="选中的道具") or None
