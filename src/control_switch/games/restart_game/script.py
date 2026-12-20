"""RestartGameScript：重启游戏怎么运行。"""

from control_switch.clients import Switch
from control_switch.flows import RestartGame
from control_switch.games.script import Script

from .session import RestartGameSession


class RestartGameScript(Script[RestartGameSession, Switch]):
    """重启这次运行 team 里每台机器上的游戏，回到游戏里可以操作为止。

    只用取图和按键，不要求读内存；游戏可能已经崩了，不检查游戏。极巨大冒险途中重启下次要付极矿石罚款。
    """

    NAME = "restart_game"
    REQUIRES = (True, True, False)

    @classmethod
    def session_class(cls) -> type[RestartGameSession]:
        return RestartGameSession

    @classmethod
    def switch_class(cls) -> type[Switch]:
        return Switch

    def run_machine(self, switch: Switch) -> None:
        RestartGame(self.sw, switch).run()
