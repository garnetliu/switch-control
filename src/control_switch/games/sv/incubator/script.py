"""IncubatorScript：孵蛋刷闪怎么运行。"""

from control_switch.games.script import Script

from .clients import IncubatorSwitch
from .flows import Fetch, Hatch, Initialize, Release
from .session import IncubatorSession


class IncubatorScript(Script[IncubatorSession, IncubatorSwitch]):
    """拿蛋、孵蛋、放生循环着刷闪光：孵出来的比亲代好就换亲代，闪光留下来发通知，其余的放生。

    不读内存。每台机器从 initialize 开始，每一步返回下一步的名字，返回 None 就是跑完了；返回的步骤不存在时报错。
    """

    NAME = "sv_incubator"
    REQUIRES = (True, True, False)

    @classmethod
    def session_class(cls) -> type[IncubatorSession]:
        return IncubatorSession

    @classmethod
    def switch_class(cls) -> type[IncubatorSwitch]:
        return IncubatorSwitch

    def run_machine(self, switch: IncubatorSwitch) -> None:
        self._run_steps(
            {
                "initialize": lambda: Initialize(self.sw, switch).run(),
                "fetch": lambda: Fetch(self.sw, switch).run(),
                "hatch": lambda: Hatch(self.sw, switch).run(),
                "release": lambda: Release(self.sw, switch).run(),
            }
        )
