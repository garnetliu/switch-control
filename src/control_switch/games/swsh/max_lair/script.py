"""MaxLairScript：极巨大冒险怎么运行。"""

from control_switch.games.script import Script

from .clients import MaxLairSwitch
from .flows import Battle, Catch, Initialize, Join, Path, SelectPokemon
from .session import MaxLairSession


class MaxLairScript(Script[MaxLairSession, MaxLairSwitch]):
    """一局一局地打极巨大冒险刷闪光：选首发和路线，打四场，最后查抓到的宝可梦有没有闪光。

    读内存可有可无。每台机器从 initialize 开始，每一步返回下一步的名字，返回 None 就是跑完了；返回的步骤不存在时报错。
    """

    NAME = "swsh_max_lair"
    REQUIRES = (True, True, False)

    @classmethod
    def session_class(cls) -> type[MaxLairSession]:
        return MaxLairSession

    @classmethod
    def switch_class(cls) -> type[MaxLairSwitch]:
        return MaxLairSwitch

    def run_machine(self, switch: MaxLairSwitch) -> None:
        # 都记好了再开始：只要一台读的数据，看它决定由哪台读
        if switch.memory is not None:
            self.sw.run_file.hacked.add(switch.name)
        self.sw.run_file.all_ready.wait()
        self._run_steps(
            {
                "initialize": lambda: Initialize(self.sw, switch).run(),
                "join": lambda: Join(self.sw, switch).run(),
                "path": lambda: Path(self.sw, switch).run(),
                "battle": lambda: Battle(self.sw, switch).run(),
                "catch": lambda: Catch(self.sw, switch).run(),
                "select_pokemon": lambda: SelectPokemon(self.sw, switch).run(),
            }
        )
