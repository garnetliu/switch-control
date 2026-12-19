"""PanelSpecies：盒子画面右边面板上的种类名。"""

from control_switch.clients import Screenshot
from control_switch.screens import ValueScreen
from control_switch.types import Rect


class PanelSpecies(ValueScreen[str]):
    """value 是面板第二行的种类名（「No.212 百变怪」里的「百变怪」）；蛋没有种类名，是「蛋」。

    不读第一行的名字：外国来的宝可梦名字是外文，种类名一直是游戏的语言。第一行只用来认蛋。
    """

    description = "面板的种类"
    SPECIES: Rect = ((0.735, 0.08), (0.86, 0.125))
    NAME: Rect = ((0.70, 0.005), (0.86, 0.07))

    def _read(self, screenshot: Screenshot) -> str | None:
        species = screenshot.read_text(self.SPECIES, label="种类名")
        if species:
            return species
        return "蛋" if screenshot.read_text(self.NAME, label="面板名字").startswith("蛋") else None
