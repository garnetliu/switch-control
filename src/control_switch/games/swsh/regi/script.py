"""RegiScript：神柱刷闪怎么运行。"""

from control_switch.games.script import Script

from .clients import RegiSwitch
from .flows import Encounter, Initialize, Restart
from .session import RegiSession


class RegiScript(Script[RegiSession, RegiSwitch]):
    """神柱刷闪。

    只用取图和按键，不要求读内存。每台机器从 initialize 开始，每一步返回下一步的名字，返回 None 就是跑完了。
    """

    NAME = "swsh_regi"
    REQUIRES = (True, True, False)

    @classmethod
    def session_class(cls) -> type[RegiSession]:
        return RegiSession

    @classmethod
    def switch_class(cls) -> type[RegiSwitch]:
        return RegiSwitch

    def run_machine(self, switch: RegiSwitch) -> None:
        self._run_steps(
            {
                "initialize": lambda: Initialize(self.sw, switch).run(),
                "encounter": lambda: Encounter(self.sw, switch).run(),
                "restart": lambda: Restart(self.sw, switch).run(),
            }
        )
