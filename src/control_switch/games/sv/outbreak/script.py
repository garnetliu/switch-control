"""OutbreakScript：大量出现刷闪怎么运行。"""

from control_switch.clients import Switch
from control_switch.games.script import Script

from .flows import Check, Initialize, Sandwich
from .session import OutbreakSession


class OutbreakScript(Script[OutbreakSession, Switch]):
    """把一个大量出现改成要刷的种类、挪到指定的地方，吃三明治、反复存档读身边的宝可梦找闪光。

    要读内存。每台机器从 initialize 开始，每一步返回下一步的名字，返回 None 就是跑完了；返回的步骤不存在时报错。
    """

    NAME = "sv_outbreak"
    REQUIRES = (True, True, True)

    @classmethod
    def session_class(cls) -> type[OutbreakSession]:
        return OutbreakSession

    @classmethod
    def switch_class(cls) -> type[Switch]:
        return Switch

    def run_machine(self, switch: Switch) -> None:
        self._run_steps(
            {
                "initialize": lambda: Initialize(self.sw, switch).run(),
                "sandwich": lambda: Sandwich(self.sw, switch).run(),
                "check": lambda: Check(self.sw, switch).run(),
            }
        )
