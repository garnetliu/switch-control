"""Catch：抓打赢的这只，决定换不换。"""

from control_switch.flows import Flow

from ..clients import MaxLairSwitch
from ..session import MaxLairSession


class Catch(Flow[MaxLairSession, MaxLairSwitch, str]):
    """普通关抓完决定要不要换成它，返回 path；首领抓完返回 select_pokemon。"""

    def run(self) -> str:
        raise NotImplementedError("catch 还没写")
