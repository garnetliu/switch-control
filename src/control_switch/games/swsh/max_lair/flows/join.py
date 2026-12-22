"""Join：开新的一局，一直到路线定下来。"""

from control_switch.clients import Switch
from control_switch.flows import Flow

from ..session import MaxLairSession


class Join(Flow[MaxLairSession, Switch, str]):
    """从研究员面前开始：选首领，选首发，定这一局走哪条路线，返回 path。"""

    def run(self) -> str:
        raise NotImplementedError("join 还没写")
