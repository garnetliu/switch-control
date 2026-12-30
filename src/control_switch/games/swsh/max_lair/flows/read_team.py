"""ReadTeam：战斗开头从战斗菜单上读队伍。"""

import logging

from control_switch.flows import Flow

from ..clients import MaxLairSwitch
from ..screens import BattleMenuTeam
from ..session import MaxLairSession


class ReadTeam(Flow[MaxLairSession, MaxLairSwitch, None]):
    """等战斗菜单上队伍的图标画好，读队伍，写进 main.toml。每场战斗第一回合每台机器都跑一次。

    每台机器读左下角自己的那只。负责读的那台再读左上角三个队友，等别的机器都读完自己的，
    三个队友里和别的机器读到的是同一只的就是那台机器，剩下的是电脑队友，按从上往下排进后面的位置。
    电脑队友从上往下是不是按位置排的，没有在真机上核对过。
    """

    def run(self) -> None:
        run_file, machine = self._sw.run_file, self._switch.name
        menu = BattleMenuTeam()
        self.wait_for(menu)
        run_file.own_pokemon[machine] = self._name(menu.own(self._sw.pokemon))
        is_reader = run_file.is_reader(machine)
        allies = [self._name(ally) for ally in menu.allies(self._sw.pokemon)] if is_reader else []
        # 等每台都读完自己的，才分得出哪个队友是机器
        run_file.all_ready.wait()
        if is_reader:
            team = self._team(allies)
            run_file.save_team(machine, team)
            names = (team.get(position) or "没认出来" for position in sorted(team))
            logging.info(f"队伍：{'、'.join(names)}")
        # 等写好了再一起往下走，后面选招式要看队伍
        run_file.all_ready.wait()

    def _team(self, allies: list[str]) -> dict[int, str]:
        """队伍里每个位置是哪只，中文名，没认出来的是空的。allies 是这台机器看到的三个队友。"""
        run_file = self._sw.run_file
        team = {
            run_file.position(name): run_file.own_pokemon.get(name, "") for name in run_file.team
        }
        machines = set(team.values())
        npcs = [ally for ally in allies if ally not in machines or not ally]
        positions = range(len(run_file.team) + 1, run_file.PLAYERS + 1)
        if len(npcs) != len(positions):
            # 有机器没认出自己的那只，分不出剩下的哪几个是电脑队友
            logging.warning(f"读到的队友是{allies}，分不出哪几个是电脑队友，电脑队友不改")
            return team
        return team | dict(zip(positions, npcs, strict=True))

    def _name(self, name_id: str) -> str:
        """中文名，没认出来的是空的。"""
        return self._sw.pokemon.pokemon(name_id).name if name_id else ""
