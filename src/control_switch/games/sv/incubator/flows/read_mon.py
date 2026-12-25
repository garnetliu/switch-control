"""ReadMon：读光标所在格子里的宝可梦。"""

from control_switch.flows import Flow

from ..clients import IncubatorSwitch
from ..screens import Panel, PanelNature
from ..session import IncubatorSession
from ..types import Judgement, Mon
from .read_ability import ReadAbility
from .read_species import ReadSpecies


class ReadMon(Flow[IncubatorSession, IncubatorSwitch, Mon]):
    """读种类和闪光；full 是 True，或者是闪光时，再读特性、六项判定词、性格，算出和目标一样的 matched。

    读完全部时面板停在性格页。蛋只读种类（「蛋」）。
    """

    def __init__(self, sw: IncubatorSession, switch: IncubatorSwitch, *, full: bool):
        super().__init__(sw, switch)
        self._full = full

    def run(self) -> Mon:
        name = ReadSpecies(self._sw, self._switch).run()
        if name == "蛋":
            return Mon(name, False)
        shiny = self.detect(Panel(), required=True).shiny()
        if not (self._full or shiny):
            return Mon(name, shiny)
        ability = ReadAbility(self._sw, self._switch).run()
        controller = self._switch.controller
        page = self.press_until(lambda: controller.click("PLUS", 0), PanelNature())
        judgements = page.judgements()
        nature = page.nature()
        return Mon(
            name, shiny, ability, nature, judgements, self._matched(ability, nature, judgements)
        )

    def _matched(
        self, ability: str, nature: str, judgements: tuple[Judgement, ...]
    ) -> tuple[int, int, int, int]:
        """和目标一样的几项，见 Mon.matched。"""
        goal = self._sw.run_file
        pairs = list(zip(goal.iv_target, judgements, strict=True))
        return (
            int(bool(goal.ability_target) and goal.ability_target in ability),
            sum(target == word for target, word in pairs if target != Judgement.BEST),
            int(not goal.nature_target or nature == goal.nature_target),
            sum(target == word for target, word in pairs if target == Judgement.BEST),
        )
