"""Initialize：开始打之前，回到游戏里，确认房主开着的是剑盾。"""

from control_switch.clients import Switch
from control_switch.flows import Flow, ReturnToGame

from ..session import MaxLairSession
from .data import GameName


class Initialize(Flow[MaxLairSession, Switch, str]):
    """回到游戏里，确认房主开着的是剑盾（不是的话 GameName 抛 FlowError），返回 join。"""

    def run(self) -> str:
        ReturnToGame(self._sw, self._switch).run()
        GameName(self._sw, self._switch).run()
        return "join"
