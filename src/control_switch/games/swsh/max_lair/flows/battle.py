"""Battle：打一场战斗。"""

from control_switch.flows import Flow

from ..clients import MaxLairSwitch
from ..session import MaxLairSession


class Battle(Flow[MaxLairSession, MaxLairSwitch, str]):
    """打赢了返回 catch，打输了返回 select_pokemon。"""

    def run(self) -> str:
        raise NotImplementedError("battle 还没写")
