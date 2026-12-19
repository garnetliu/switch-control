"""PanelAbility：盒子画面右边面板能力页上的特性。"""

from control_switch.clients import Screenshot
from control_switch.screens import ValueScreen
from control_switch.types import Rect


class PanelAbility(ValueScreen[str]):
    """value 是能力页上的特性，面板要先在能力页。"""

    description = "面板的特性"
    ABILITY: Rect = ((0.76, 0.53), (0.95, 0.585))

    def _read(self, screenshot: Screenshot) -> str | None:
        return screenshot.read_text(self.ABILITY, label="特性") or None
