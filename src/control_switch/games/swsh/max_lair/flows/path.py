"""Path：沿着路线走到下一场战斗。"""

from control_switch.clients import Switch
from control_switch.flows import Flow

from ..session import MaxLairSession


class Path(Flow[MaxLairSession, Switch, str]):
    """走岔路口，处理路上的研究员、背包客、树果，进入战斗时返回 battle。"""

    def run(self) -> str:
        raise NotImplementedError("path 还没写")
