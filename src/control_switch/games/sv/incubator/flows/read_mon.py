"""ReadMon：读光标所在格子里的宝可梦。"""

from control_switch.clients import Device
from control_switch.flows import Flow

from ..screens import PanelJudgements, PanelJudgePage, PanelNature, PanelShiny, PanelSpecies
from ..session import IncubatorSession
from ..types import Mon
from .read_ability import ReadAbility


class ReadMon(Flow[IncubatorSession, Mon]):
    """读种类和闪光；full 是 True，或者是闪光时，再读特性、六项判定词、性格，算出和目标一样的 matched。

    读完全部时面板停在评定页。蛋只读种类（「蛋」）。
    """

    def __init__(self, sw: IncubatorSession, device: Device, *, full: bool):
        super().__init__(sw, device)
        self._full = full

    def run(self) -> Mon:
        name = self.read_value(PanelSpecies())
        if name == "蛋":
            return Mon(name, False)
        shiny = self.read_value(PanelShiny())
        if not (self._full or shiny):
            return Mon(name, shiny)
        ability = ReadAbility(self._sw, self._device).run()
        controller = self._device.controller
        self.press_until(lambda: controller.click("PLUS", 0), PanelJudgePage())
        judgements = self.read_value(PanelJudgements())
        nature = self.read_value(PanelNature())
        return Mon(
            name, shiny, ability, nature, judgements, self._matched(ability, nature, judgements)
        )

    def _matched(
        self, ability: str, nature: str, judgements: tuple[str, ...]
    ) -> tuple[int, int, int, int]:
        """和目标一样的几项，见 Mon.matched。"""
        sw = self._sw
        pairs = list(zip(sw.iv_target, judgements, strict=True))
        return (
            int(bool(sw.ability_target) and sw.ability_target in ability),
            sum(target == word for target, word in pairs if target != "最棒"),
            int(not sw.nature_target or nature == sw.nature_target),
            sum(target == word for target, word in pairs if target == "最棒"),
        )
