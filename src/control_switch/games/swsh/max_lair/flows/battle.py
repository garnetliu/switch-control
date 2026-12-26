"""Battle：打一场战斗。"""

import logging
from collections.abc import Callable, Sequence

from control_switch.flows import Flow
from control_switch.screens import Screen

from ..clients import MaxLairSwitch, War
from ..screens import (
    ActionChosen,
    BattleMenu,
    Defeated,
    DialogBattleText,
    MoveMenu,
    OpponentList,
)
from ..session import MaxLairSession
from ..types import TERRAIN_NAMES, WEATHER_NAMES, Field, Pokemon
from .use_move import UseMove


class Battle(Flow[MaxLairSession, MaxLairSwitch, str]):
    """打赢了返回 catch，打输了返回 select_pokemon。

    从打赢了几场知道现在是第几场，第 4 场是首领。
    每台机器都要跑，共用的数据只由一台机器写。
    """

    # 赢了几场之后打首领
    _BOSS_WINS = 3

    def __init__(self, sw: MaxLairSession, switch: MaxLairSwitch):
        super().__init__(sw, switch)
        run_file = sw.run_file
        if run_file.round is None:
            raise RuntimeError("还没有开始一局，不能战斗")
        self._round = run_file.round
        self._war = War(sw.pokemon, self._own(), self._teammates())
        # 战斗里最近的一句话
        self._text = ""

    def run(self) -> str:
        logging.info(f"battle => 第 {self._round.wins + 1} 场")
        step = "battle"
        while step == "battle":
            step = self.wait_for(*self._cases())
        return step

    def _cases(self) -> list[tuple[Screen, Callable[[], str]]]:
        """战斗里等的画面和等到之后做什么，做完返回下一步，还没打完的是 battle。"""
        menu = BattleMenu()
        dialog = DialogBattleText(self._text)
        return [
            # 等多久按排在第一个的算
            (dialog, lambda: self._read_dialog(dialog)),
            (menu, lambda: self._take_turn(menu)),
            # UseMove 当成已经选好了，招式列表又出来的，接着选
            (MoveMenu(), self._use_move),
            (Defeated(), self._lose),
        ]

    # 轮到自己

    def _take_turn(self, menu: BattleMenu) -> str:
        """新的一回合：自己倒下了就助威，没倒下就出招。"""
        self._war.start_turn()
        if self._war.opponent is None:
            opponent = self._war.opponent = self._find_opponent(menu)
            name = "" if opponent is None else opponent.name
            self._sw.run_file.save_opponent(self._switch.name, name)
        if not menu.is_cheering():
            return self._use_move()
        logging.info("自己倒下了，助威")
        self._war.faint()
        self.press_until(lambda: self._switch.controller.click("A", 0), ActionChosen())
        return "battle"

    def _use_move(self) -> str:
        """选一个招式用出去。"""
        UseMove(self._sw, self._switch, self._war).run()
        return "battle"

    # 战斗里的文字

    def _read_dialog(self, dialog: DialogBattleText) -> str:
        """把写着的话写进日志，看写的是什么，做对应的事。"""
        self._text = dialog.text()
        logging.info(f"战斗文字：{self._text}")
        # 「现在是使用精灵球的好机会！」：打赢了
        if "好机会" in self._text:
            return "catch"
        # 「凛香的直冲熊倒下了！」：自己的、队友的都是
        if "倒下了" in self._text:
            return self._count_faint()
        # 「周围充满了化学变化气体！」
        if "充满了化学变化气体" in self._text:
            self._war.has_gas = True
        self._change_field(dialog.change_field(self._war.field))
        return "battle"

    def _count_faint(self) -> str:
        """有一只倒下了，次数用完就是输了。"""
        run_file = self._sw.run_file
        run_file.add_faint(self._switch.name)
        return "battle" if run_file.lives_left > 0 else "select_pokemon"

    def _change_field(self, field: Field) -> None:
        """天气、场地变了的，记下来，写进日志。"""
        if field == self._war.field:
            return
        weather = WEATHER_NAMES[field.weather] if field.weather else "没有"
        terrain = TERRAIN_NAMES[field.terrain] if field.terrain else "没有"
        logging.info(f"天气：{weather}，场地：{terrain}")
        self._war.field = field

    @staticmethod
    def _lose() -> str:
        """打输了，去选要带走的宝可梦。"""
        logging.info("打输了，被风刮到巢穴外")
        return "select_pokemon"

    # 场上是谁

    def _own(self) -> str:
        """自己现在用的，中文名，不知道是空的。"""
        used = self._sw.run_file.machine(self._switch.name).used_pokemon
        return used[-1] if used else ""

    def _teammates(self) -> list[str]:
        """三个队友，中文名，不知道是哪只的是空的。"""
        names = {member.position: member.pokemon for member in self._round.team}
        run_file = self._sw.run_file
        own = run_file.position(self._switch.name)
        return [
            names.get(position, "")
            for position in range(1, run_file.PLAYERS + 1)
            if position != own
        ]

    def _find_opponent(self, menu: BattleMenu) -> Pokemon | None:
        """对手是谁：读画面上方的名字，读不出来或者有重名的按 Y 比图标，不知道是 None。

        认出来的和 main.toml 里记的比，不一样记警告，没记的不比。
        """
        wins = self._round.wins
        is_boss = wins == self._BOSS_WINS
        title = "首领" if is_boss else "对手"
        pool = self._sw.pokemon.bosses if is_boss else self._sw.pokemon.rentals
        name = menu.opponent(pokemon.card_name for pokemon in pool.values())
        # 例如野蛮鲈鱼有红条纹、蓝条纹两只
        same = [name_id for name_id, pokemon in pool.items() if pokemon.card_name == name]
        name_id = same[0] if len(same) == 1 else self._compare_icons(same or list(pool))
        if name_id is None:
            logging.warning(f"没认出第 {wins + 1} 场的{title}是谁")
            return None
        opponent = pool[name_id]
        expected = self._round.boss if is_boss else self._chosen_opponent()
        if expected and opponent.name != expected:
            logging.warning(f"第 {wins + 1} 场的{title}和记的{expected}不一样")
        return opponent

    def _compare_icons(self, name_ids: Sequence[str]) -> str | None:
        """按 Y 打开宝可梦列表，看对手的图标最像 name_ids 里的哪一只，再按 B 回到战斗菜单。

        倒计时到了、游戏自己选了，列表没打开的是 None。
        """
        controller = self._switch.controller
        opponents = OpponentList()
        reached = self.press_until(lambda: controller.click("Y", 0), opponents, ActionChosen())
        if reached is not opponents:
            return None
        name_id = opponents.opponent(name_ids, self._sw.pokemon)
        self.press_until(lambda: controller.click("B", 0), BattleMenu(), ActionChosen())
        return name_id

    def _chosen_opponent(self) -> str:
        """路线图上这一场选的是哪只，中文名，不知道是空的。"""
        route, wins = self._sw.run_file.route, self._round.wins
        if route is None or wins >= len(route.path):
            return ""
        return route.nodes[wins][route.path[wins]].pokemon
