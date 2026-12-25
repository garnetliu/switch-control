"""Initialize：开始打之前，看停在哪个画面，决定从哪一步开始。"""

import logging

from control_switch.clients import FlowError, WaitTimeoutError
from control_switch.flows import Flow, RestartGame, ReturnToGame
from control_switch.games.swsh.screens import DialogWhiteGone

from ..clients import MaxLairSwitch
from ..screens import (
    BattleMenu,
    InternetConnecting,
    InternetMenu,
    InternetMenuGone,
    PokemonAppeared,
    Researcher,
    ResearcherMenu,
    SelectPokemonMenu,
)
from ..session import MaxLairSession
from .game_name import GameName


class Initialize(Flow[MaxLairSession, MaxLairSwitch, str]):
    """回到游戏里，确认开着的是剑盾（GameName，不是的话抛 FlowError），再看停在哪个画面，决定从哪一步开始。

    最后等所有机器都确认好，再一起返回。
    """

    # 打赢这么多场，只剩首领，就接着打
    RESUME_WINS = 3

    def run(self) -> str:
        ReturnToGame(self._sw, self._switch).run()
        GameName(self._sw, self._switch).run()
        step = self._find_step()
        self._sw.run_file.all_ready.wait()
        return step

    def _find_step(self) -> str:
        """一直按 B，等到能接着做的画面，返回从哪一步开始。正在对话的、战斗里停在选招式或者选对象的，按 B 会退出来。

        1. 站在研究员面前：开新的一局，返回 join。
        2. 首领出现或者战斗菜单：看 main.toml 里的记录能不能接着打（_resume_battle）。
        3. 选要带走的宝可梦：返回 select_pokemon。
        4. 都等不到：有没打完的一局就重启游戏，重新开始，返回 join；没有的抛 WaitTimeoutError。
        """
        controller = self._switch.controller
        try:
            reached = self.press_until(
                lambda: controller.click("B", 0),
                Researcher(),
                PokemonAppeared(),
                BattleMenu(),
                SelectPokemonMenu(),
            )
        except WaitTimeoutError:
            if self._sw.run_file.unfinished_round is None:
                raise
            return self._restart()
        logging.info(f"现在的画面是{reached.description}")
        if isinstance(reached, Researcher):
            return self._start_join()
        if isinstance(reached, SelectPokemonMenu):
            return "select_pokemon"
        return self._resume_battle()

    def _start_join(self) -> str:
        """确认站在研究员面前、能对话，要联网的连接互联网，返回 join。"""
        self._check_researcher()
        self._connect_internet()
        return "join"

    def _resume_battle(self) -> str:
        """正在战斗：main.toml 里记着打赢了第三场、只剩首领的，接着打，返回 battle；别的重启游戏，返回 join。"""
        unfinished = self._sw.run_file.unfinished_round
        if unfinished is not None and unfinished.wins == self.RESUME_WINS:
            logging.info("上一局没打完，打赢了 3 场，接着打首领")
            return "battle"
        return self._restart()

    def _restart(self) -> str:
        """这一局不能接着打：重启游戏，重新开始一局，返回 join。这一局的记录留着，join 开始新的一局时换掉。"""
        logging.info("这一局不能接着打，重启游戏重新开始")
        RestartGame(self._sw, self._switch).run()
        return self._start_join()

    def _check_researcher(self) -> None:
        """和研究员说话，到菜单出来再关掉。不在研究员面前等不到菜单，抛 WaitTimeoutError。

        上一局中途退出的，菜单之前会先提醒交极矿石罚款，光标默认在「是」上，按 A 就交了。
        """
        controller = self._switch.controller
        self.press_until(lambda: controller.click("A", 0), ResearcherMenu())
        self.press_until(lambda: controller.click("B", 0), DialogWhiteGone())
        logging.info("在研究员面前，可以对话")

    def _connect_internet(self) -> None:
        """用互联网组队时才连接，本地连接的什么都不做。能读内存的机器（破解的）不能联网，抛 FlowError。

        从研究员面前开始：按 Y 打开 Y 通信，还是本地连接的按 + 连接互联网，一直按 B 退出来。
        只管按键，不检查连上了没有：没开通 Nintendo Switch Online 的会弹出提示，也按 B 关掉。
        """
        if self._sw.run_file.connection != "online":
            return
        if self._switch.memory is not None:
            raise FlowError(f"{self._switch.name} 是破解的，不能连接互联网", self._grab())
        click = self._switch.controller.click
        internet_menu = self.press_until(lambda: click("Y", 0), InternetMenu())
        if internet_menu.is_local():
            self.press_until(lambda: click("PLUS", 0), InternetConnecting())
        # 正在连接时按 B 没有反应，连完了才退得出来
        self.press_until(lambda: click("B", 0), InternetMenuGone())
        logging.info("按过连接互联网了，没有检查连上了没有")
