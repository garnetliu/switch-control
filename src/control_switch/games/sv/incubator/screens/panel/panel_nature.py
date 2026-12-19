"""PanelNature：盒子画面右边面板评定页上的性格。"""

from control_switch.clients import Screenshot
from control_switch.screens import ValueScreen
from control_switch.types import Rect


class PanelNature(ValueScreen[str]):
    """value 是评定页「性格」右边那一格的字，面板要先在评定页。"""

    description = "面板的性格"
    NATURE: Rect = ((0.755, 0.535), (0.86, 0.58))

    def _read(self, screenshot: Screenshot) -> str | None:
        return screenshot.read_text(self.NATURE, label="性格") or None
