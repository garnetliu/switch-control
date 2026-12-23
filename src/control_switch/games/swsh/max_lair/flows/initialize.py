"""Initialize：开始打之前，看上次有没有没打完的一局，没有就确认站在研究员面前。"""

import logging

from control_switch.clients import Switch
from control_switch.flows import Flow, RestartGame, ReturnToGame
from control_switch.games.swsh.screens import DialogWhiteGone

from ..screens import BattleMenu, PokemonAppeared, ResearcherMenu
from ..session import MaxLairSession
from .data import GameName


class Initialize(Flow[MaxLairSession, Switch, str]):
    """回到游戏里，确认房主开着的是剑盾（不是的话 GameName 抛 FlowError），再决定从哪一步开始。

    1. 上一局打赢了第三场、还没打赢首领：等到首领战，返回 battle。
    2. 上一局打到了 select_pokemon，或者打赢了首领：返回记录的那一步。
    3. 上一局停在别的地方：重启游戏，重新开始一局。这一局的记录留着，join 开始新的一局时换掉，
       中途再停一次，下次启动还会重启。
    4. 重新开始的，和没有上一局的：确认站在研究员面前、能对话，返回 join。
    """

    # 打赢这么多场，只剩首领，就接着打
    RESUME_WINS = 3
    # 打赢首领时一共赢了这么多场
    ALL_WINS = 4

    def run(self) -> str:
        ReturnToGame(self._sw, self._switch).run()
        GameName(self._sw, self._switch).run()
        unfinished = self._sw.shared.unfinished_round
        if unfinished is not None:
            if unfinished.step == "select_pokemon" or unfinished.wins == self.ALL_WINS:
                logging.info(
                    f"上一局没打完，打赢了 {unfinished.wins} 场，从 {unfinished.step} 接着打"
                )
                return unfinished.step
            if unfinished.wins == self.RESUME_WINS:
                logging.info("上一局没打完，打赢了 3 场，接着打首领")
                return self._resume_battle()
            logging.info(
                f"上一局没打完，只打赢了 {unfinished.wins} 场，停在 {unfinished.step}，重启游戏重新开始"
            )
            RestartGame(self._sw, self._switch).run()
        self._check_researcher()
        return "join"

    def _resume_battle(self) -> str:
        """一直按 B，等到首领出现或者战斗菜单出来，返回 battle。都等不到抛 WaitTimeoutError。

        不管停在哪个画面：打赢第三场之后的画面有倒计时，停着的时候游戏自己会往下走。
        停在招式列表上的，按 B 回到战斗菜单。
        """
        controller = self._switch.controller
        reached = self.press_until(
            lambda: controller.click("B", 0), PokemonAppeared(), BattleMenu()
        )
        logging.info(f"等到了{reached.description}，接着打首领")
        return "battle"

    def _check_researcher(self) -> None:
        """和研究员说话，到菜单出来再关掉。不在研究员面前等不到菜单，抛 WaitTimeoutError。

        上一局中途退出的，菜单之前会先提醒交极矿石罚款，光标默认在「是」上，按 A 就交了。
        """
        controller = self._switch.controller
        self.press_until(lambda: controller.click("A", 0), ResearcherMenu())
        self.press_until(lambda: controller.click("B", 0), DialogWhiteGone())
        logging.info("在研究员面前，可以对话")
