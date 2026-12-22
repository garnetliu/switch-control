"""Initialize：开始打之前，确认开着的是剑盾，回到游戏里。"""

from control_switch.clients import FlowError, Switch
from control_switch.flows import Flow, ReturnToGame

from ..session import MaxLairSession


class Initialize(Flow[MaxLairSession, Switch, str]):
    """回到游戏里，返回 join。能读内存的机器先检查前台是不是剑盾，不能读内存的不检查。"""

    def run(self) -> str:
        self._check_game()
        ReturnToGame(self._sw, self._switch).run()
        return "join"

    def _check_game(self) -> None:
        """能读内存时，前台不是剑盾抛 FlowError。"""
        if self._switch.memory is None:
            return
        title_id = self._switch.memory.title_id().strip().upper()
        if title_id not in self._sw.config.title_ids:
            raise FlowError(
                f"前台不是剑盾（Title ID {title_id or '没有游戏在运行'}）", self._grab()
            )
