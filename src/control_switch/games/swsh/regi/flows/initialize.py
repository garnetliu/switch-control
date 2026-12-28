"""Initialize：确认按键送得到，回到游戏里。"""

from control_switch.flows import Flow, ReturnToGame

from ..clients import RegiSwitch
from ..session import RegiSession


class Initialize(Flow[RegiSession, RegiSwitch, str]):
    """回到游戏里，去遇敌。人要站在神柱的石像前，并且在这里存过档。"""

    def run(self) -> str:
        ReturnToGame(self._sw, self._switch).run()
        return "encounter"
