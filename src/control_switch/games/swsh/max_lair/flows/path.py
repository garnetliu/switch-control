"""Path：沿着路线走到下一场战斗。"""

from control_switch.flows import Flow

from ..clients import MaxLairSwitch
from ..session import MaxLairSession


class Path(Flow[MaxLairSession, MaxLairSwitch, str]):
    """走岔路口，处理路上的研究员、背包客、树果，进入战斗时返回 battle。"""

    def run(self) -> str:
        raise NotImplementedError("path 还没写")
