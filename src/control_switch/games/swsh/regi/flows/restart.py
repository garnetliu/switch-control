"""Restart：重启游戏，再去遇敌。"""

from control_switch.flows import Flow, RestartGame

from ..clients import RegiSwitch
from ..session import RegiSession


class Restart(Flow[RegiSession, RegiSwitch, str]):
    """重启游戏，回到石像前存档的地方。读档时不等画面，下一步一直按 A 就能进游戏、碰石像。"""

    def run(self) -> str:
        RestartGame(self._sw, self._switch).run()
        return "encounter"
