"""Catch：抓打赢的这只，决定换不换。"""

from control_switch.clients import Switch
from control_switch.flows import Flow

from ..session import MaxLairSession


class Catch(Flow[MaxLairSession, Switch, str]):
    """普通关抓完决定要不要换成它，返回 path；首领抓完返回 select_pokemon。"""

    def run(self) -> str:
        raise NotImplementedError("catch 还没写")
