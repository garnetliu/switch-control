"""MaxLairRunFile：极巨大冒险的 main.toml，也是所有机器共用的数据。"""

import logging
import threading
import time
from collections.abc import Mapping
from dataclasses import asdict, fields, replace
from pathlib import Path
from typing import Any, ClassVar

import tomlkit

from control_switch.clients import RunFile, RunFileError, Screenshot

from ..types import (
    BALLS,
    CONNECTIONS,
    CaughtPokemon,
    Connection,
    MachineData,
    Member,
    Node,
    Plan,
    Record,
    Round,
    Route,
    ScientistGift,
    Shiny,
    Swap,
    SwapEvent,
    Teammate,
)
from .pokemon_data import PokemonData


class MaxLairRunFile(RunFile):
    """极巨大冒险的 main.toml，也是所有机器共用的数据，一次运行只有一个。team 的第一台是房主。

    脚本自己记的在 [round]、[route]、[starters]、[record]、[machines] 里，改它们用这里的方法，文件一起改；
    [machines] 里的有几项用的人也可以自己填。
    写数据的方法每台机器都调，machine 是哪台在调；整个队伍一份的由哪台写在方法里判断，别的机器什么都不做。
    """

    # 一个队伍几个人，人不够的由电脑队友补上
    PLAYERS = 4
    # 一局里整个队伍一共倒下几次就输
    LIVES = 4
    # 赢了几场之后打首领
    BOSS_WINS = 3
    # 没认出来的宝可梦在文件里的写法
    _UNKNOWN = "没认出来"

    SETTINGS: ClassVar[str] = (
        "# 等几个真人加入队伍，不等就写 0；加上 team 里的机器超过 4 个时，只等到满 4 个\n"
        "humans = 0\n"
        '# 用什么连接组队："local" 本地连接，"online" 互联网\n'
        'connection = "local"\n'
        '# 打哪只首领，写中文名，例如 "盖欧卡"，房主的研究员给选的里面没有它就打第一只；留着 "" 就是选「不指定」\n'
        'boss = ""\n'
        "\n"
        "# 每台机器自己的数据，可以不填\n"
        "# 一台机器写一段，把 xxxx 换成上面 team 里的机器名，例如 [machines.living]；有几台就复制几段\n"
        "[machines.xxxx]\n"
        "# 极矿石的数量，脚本读到了会改成读到的；房主的小于 50 不用 keep path\n"
        "ore = 100\n"
        "# 抓 boss 用什么球，还有几个；脚本读到了会改成读到的，少于 10 个会提醒\n"
        'boss_ball = "究极球"\n'
        "boss_ball_count = 100\n"
        "# 抓普通的宝可梦用什么球，还有几个\n"
        'pokemon_ball = "究极球"\n'
        "pokemon_ball_count = 100\n"
    )

    # 正在打的这一局，启动时是上一次的，还没开始过是空的
    round: Round
    # 这一局的路线图和选的路线，还不知道是 None
    route: Route | None
    # 路上依次可以换宝可梦的地方，按 seed 算的才有。记了谁换的到了那里直接用，不重新算
    swaps: tuple[Swap, ...]
    # 开局按 seed 推的开始时的四只，按位置排，没有 seed 是空的。swaps 是按这四只推的，实际选的不一样要写警告
    starter_team: tuple[Member, ...]
    # 租借宝可梦的中文名 → 打这一局的首领的分，每台机器选首发时看它。按 seed 算的一次有六只，没算的看到一只算一只
    starters: dict[str, float]
    # 战绩，一局都没开始过是空的
    record: Record

    def __init__(self, directory: Path):
        super().__init__(directory)
        # 下面几样只在这次运行里用，不写进文件
        # 能读内存的机器（破解的），每台开始跑的时候自己记
        self.hacked: set[str] = set()
        # 等所有机器都到了再一起往下走，每台都要调一次 wait；叫停时打断，在等的线程抛 BrokenBarrierError
        self.all_ready = threading.Barrier(len(self.team))
        # 这一局组队用的密码，8 位数字，房主开房间时定
        self.link_code = ""
        # 刚抓到的、研究员给的由队伍里第几个位置换，从 1 开始，没有人换是 0
        self.swap_taker = 0
        # 机器名 → 它这一局查闪光的结果，按抓到的先后，打完一局时每台自己记，一只没抓的没有
        self.shiny_checks: dict[str, tuple[CaughtPokemon, ...]] = {}
        # 机器名 →（抓到的第几只，从 0 开始 → 它在列表上的图），每只闪光和最后一只各有一张，跟战报、闪光一起发
        self.list_images: dict[str, dict[int, Screenshot]] = {}
        # 机器名 →（抓到的第几只，从 0 开始 → 它的资料页的图），只有闪光的有
        self.shiny_images: dict[str, dict[int, Screenshot]] = {}
        # 机器名 → 它自己那只，中文名，没认出来是空的：选首发时是选的那只，每场战斗开头换成在自己画面上读到的。读队伍时用来分出哪只是机器的
        self.own_pokemon: dict[str, str] = {}
        # 下一局用不用 keep path 和原因，写战报用
        self.keep_path_reason = ""

    @property
    def round_boss(self) -> str:
        """这一局实际打的首领，中文名，不知道是谁是空的。"""
        return self.round.boss

    @property
    def chosen_boss(self) -> str:
        """这一局房主在菜单里选的首领，中文名，选了「不指定」是空的。"""
        return self.round.chosen_boss

    @property
    def won(self) -> bool:
        """这一局是不是赢了：首领也打赢了。"""
        return self.round.wins > self.BOSS_WINS

    @property
    def chosen_route(self) -> Route:
        """这一局的路线图和选的路线，选好首发之后才能用。"""
        assert self.route is not None
        return self.route

    @property
    def lives_left(self) -> int:
        """这一局整个队伍还能倒下几次。"""
        return self.LIVES - sum(self.round.faints)

    @property
    def opponent(self) -> str:
        """现在这一场的对手，中文名，没认出来、还没记的是空的。"""
        name = "".join(self.round.opponents[self.round.wins : self.round.wins + 1])
        return "" if name == self._UNKNOWN else name

    @property
    def host(self) -> str:
        """房主：team 的第一台。"""
        return self.team[0]

    def is_host(self, machine: str) -> bool:
        """machine 是不是房主。"""
        return machine == self.host

    def is_reader(self, machine: str) -> bool:
        """只要一台读的数据，是不是由 machine 读：team 里第一台能读内存的，都不能就是房主。"""
        return machine == next((name for name in self.team if name in self.hacked), self.team[0])

    def position(self, machine: str) -> int:
        """machine 在队伍里第几个位置，从 1 开始，1 是房主。"""
        return self.team.index(machine) + 1

    def machine(self, name: str) -> MachineData:
        """机器 name 自己的数据，什么都没记过的是空的。"""
        return self.machines.get(name, MachineData())

    def clear_round(self, machine: str) -> None:
        """开始新的一局时清掉上一局的数据。每台机器都调，machine 是哪台在调。

        不清的：每台机器的极矿石、用什么球、球的数量。
        """
        # 每台机器清自己的
        self.shiny_checks.pop(machine, None)
        self.list_images.pop(machine, None)
        self.shiny_images.pop(machine, None)
        # 下面要清的都是所有机器共用的，只由房主清一次
        if not self.is_host(machine):
            return
        # 上一局用了 keep path 的留着，这一局接着用
        if not self.record.keep_path:
            self._clear_route()

        for name in list(self.machines):
            self.update_machine(name, used_pokemon=(), turns=())
        # 记下新的一局开始了：现在在 join 这一步，赢了 0 场，开始时间是现在
        # 脚本中途停了，下次启动时 Initialize 看它决定接着打还是重新开始
        # 首领先留着上一局的，save_plan 知道了这一局的，比过是不是同一只再换掉
        # 玩家先按要等的人数写，save_player_count 数到了实际的再改
        new_round = Round(
            step="join",
            wins=0,
            started=time.time(),
            boss=self.round_boss,
            player_count=len(self.team) + self.humans,
        )
        self.round = new_round
        self._update_table("round", asdict(new_round))

    def save_step(self, machine: str, step: str) -> None:
        """记下现在打到哪一步，step 是步骤名。"""
        if self.is_reader(machine):
            self._update_round(step=step)

    def save_chosen_boss(self, machine: str, boss: str) -> None:
        """记下房主在菜单里选的首领，中文名，空的是「不指定」。每台机器都调，machine 是哪台在调。

        只记房主选的，别的机器什么都不做。选的和上一局打的不是同一只，上一局用了 keep path 也不能接着用，清掉。
        要在 clear_round 之后调。
        """
        if not self.is_host(machine):
            return
        self._update_round(chosen_boss=boss)
        if self.record.keep_path and boss != self.round_boss:
            self._update_record(keep_path=False, path_results=())
            self._clear_route()

    def save_player_count(self, machine: str, count: int) -> None:
        """记下队伍里实际有几个玩家，机器和真人都算。只记房主数的。要在 clear_round 之后、save_plan 之前调。"""
        if self.is_host(machine):
            self._update_round(player_count=count)
            logging.info(f"队伍里有 {count} 个玩家")

    def save_plan(self, machine: str, plan: Plan | None) -> None:
        """记下这一局实际打的首领、路线图、首发的分、推的开始时的四只。不由这台读的 plan 是 None。

        和上一局打的不是同一只，战绩从头记。要在 save_chosen_boss 之后调。
        """
        if plan is None or not self.is_reader(machine):
            return
        if plan.boss != self.round_boss:
            new_record = Record()
            self.record = new_record
            self._delete_table("record")
            self._update_table("record", asdict(new_record))
        self._update_round(boss=plan.boss)
        if plan.route is not None:
            self.save_route(machine, plan.route)
        self._save_swaps(plan.swaps)
        self.starter_team = plan.team
        self._replace_tables("starter_team", map(asdict, plan.team))
        self.save_starters(plan.starters)

    def _clear_route(self) -> None:
        """清掉路线图、路上可以换宝可梦的地方、推的开始时的四只和首发的分。"""
        self.route = None
        self._delete_table("route")
        self.swaps = ()
        self._replace_tables("swaps", ())
        self.starter_team = ()
        self._replace_tables("starter_team", ())
        self.starters = {}
        self._delete_table("starters")

    def _update_round(self, **changes: Any) -> None:
        """改这一局的数据，changes 是 Round 的字段。"""
        new_round = replace(self.round, **changes)
        self.round = new_round
        values = asdict(new_round)
        self._update_table("round", {key: values[key] for key in changes})

    def _update_record(self, **changes: Any) -> None:
        """改战绩，changes 是 Record 的字段。"""
        new_record = replace(self.record, **changes)
        self.record = new_record
        values = asdict(new_record)
        self._update_table("record", {key: values[key] for key in changes})

    def update_machine(self, machine: str, **changes: Any) -> None:
        """改 machine 自己的数据，changes 是 MachineData 的字段，值是 None 的是没读到，不改。"""
        changes = {key: value for key, value in changes.items() if value is not None}
        self.machines[machine] = replace(self.machine(machine), **changes)
        self._update_table(f"machines.{machine}", changes)

    def add_used_pokemon(self, machine: str, name: str) -> None:
        """machine 换上了 name（中文名），记在用过的宝可梦最后面；name 是空的是没认出来，也要记，才知道换了几次。"""
        used = self.machine(machine).used_pokemon
        self.update_machine(machine, used_pokemon=(*used, name or self._UNKNOWN))

    def save_swap_taker(self, machine: str, taker: int | None) -> None:
        """记下由队伍里第几个位置换，没有人换是 0。不写进文件。不由这台算的 taker 是 None。"""
        if taker is not None and self.is_reader(machine):
            self.swap_taker = taker

    def find_swap(self, event: SwapEvent, place: str) -> Swap | None:
        """swaps 里在 place 的 event 这一次，没有是 None。"""
        return next(
            (swap for swap in self.swaps if (swap.event, swap.place) == (event, place)), None
        )

    def replace_member(self, machine: str, position: int, name: str) -> None:
        """队伍里第 position 个位置换成 name（中文名），满血；原来不知道是哪只的加上。"""
        if not self.is_reader(machine):
            return
        members = {member.position: member for member in self.round.team}
        members[position] = Member(position, name, hp=1.0)
        self._update_round(team=tuple(members[number] for number in sorted(members)))

    def save_starter_team(self, machine: str) -> None:
        """记下开始时的队伍：机器的是实际选的，电脑队友的是推的，没推过的不知道。要等每台都选好、记进 own_pokemon 再调。

        机器选的和推的不一样写警告。电脑队友的等第一场开头读到队伍，save_team 再比。
        """
        if not self.is_reader(machine):
            return
        members = {member.position: member for member in self.starter_team}
        chosen = {self.position(name): self.own_pokemon[name] for name in self.team}
        self._warn_changed(members, chosen)
        members |= {number: Member(number, name, hp=1.0) for number, name in chosen.items()}
        self._update_round(team=tuple(members[number] for number in sorted(members)))

    def save_team(self, machine: str, names: Mapping[int, str]) -> None:
        """记下队伍里每个位置现在是哪只（中文名），位置从 1 开始。没认出来的是空的，那个位置不改。每场开头调。

        和原来是同一只的血量不动，换了的满血。也记成现在这一场的队伍，战报用。
        swaps 里记了谁换的，这时队伍应该和原来记的一样，不一样写警告，按读到的改。
        """
        if not self.is_reader(machine):
            return
        old = {member.position: member for member in self.round.team}
        if self.swaps and all(swap.taker is not None for swap in self.swaps):
            self._warn_changed(old, names)
        team = []
        for position in range(1, self.PLAYERS + 1):
            member, name = old.get(position), names.get(position, "")
            if name and (member is None or member.pokemon != name):
                member = Member(position, name, hp=1.0)
            if member is not None:
                team.append(member)
        known = {member.position: member.pokemon for member in team}
        names_now = tuple(
            known.get(position, self._UNKNOWN) for position in range(1, self.PLAYERS + 1)
        )
        self._update_round(
            team=tuple(team), teams=(*self._battles_before(self.round.teams, ()), names_now)
        )

    @staticmethod
    def _warn_changed(expected: Mapping[int, Member], names: Mapping[int, str]) -> None:
        """读到的队伍 names 和记的 expected 不一样的位置写警告，没认出来的、没记的不比。"""
        for position, member in expected.items():
            name = names.get(position, "")
            if name and name != member.pokemon:
                logging.warning(
                    f"队伍第 {position} 个位置应该是{member.pokemon}，实际是{name}，按实际的改"
                )

    def save_hps(self, machine: str, hps: Mapping[int, float | None]) -> None:
        """记下队伍里每个位置的血量比例，没读到的是 None，不改。"""
        if not self.is_reader(machine):
            return
        self._update_round(
            team=tuple(
                member if (hp := hps[member.position]) is None else replace(member, hp=hp)
                for member in self.round.team
            )
        )

    def save_opponent(self, machine: str, name: str) -> None:
        """记下现在这一场的对手（中文名），写进日志，已经记过的换掉；name 是空的是没认出来。"""
        if not self.is_reader(machine):
            return
        before = self._battles_before(self.round.opponents, self._UNKNOWN)
        self._update_round(opponents=(*before, name or self._UNKNOWN))
        if name:
            logging.info(f"第 {self.round.wins + 1} 场的对手是{name}")

    def add_win(self, machine: str) -> None:
        """现在这一场打赢了。"""
        if self.is_reader(machine):
            self._update_round(wins=self.round.wins + 1)

    def add_caught(self, machine: str, name: str) -> None:
        """记下这一场抓到了 name，没认出来是空的。"""
        if not self.is_reader(machine):
            return
        self._update_round(caught=(*self.round.caught, name or self._UNKNOWN))
        self._update_record(caught_total=self.record.caught_total + 1)

    def finish_round(self, machine: str, keep_path: bool, reason: str) -> None:
        """这一局打完了：战绩加上这一局赢没赢、出的闪光，记下下一局用不用 keep path 和原因。要等每台都记好 shiny_checks 再调。"""
        if not self.is_reader(machine):
            return
        self.keep_path_reason = reason
        results = (*self.record.results, self.won)
        self._update_record(
            results=results,
            keep_path=keep_path,
            path_results=(*self.record.path_results, self.won) if keep_path else (),
            shinies=(*self.record.shinies, *self._round_shinies(len(results))),
        )

    def _round_shinies(self, round_number: int) -> list[Shiny]:
        """这一局每台机器出的闪光，round_number 是第几局。"""
        now = time.strftime("%Y-%m-%d %H:%M:%S")
        return [
            Shiny(now, name, round_number, battle, pokemon.name)
            for name, checks in self.shiny_checks.items()
            for battle, pokemon in enumerate(checks, start=1)
            if pokemon.is_shiny
        ]

    def save_faints(self, machine: str, total: int) -> None:
        """记下这一局一共倒下了 total 次，写进日志。比已经记的多的算在现在这一场，不比它多的不改。"""
        added = total - sum(self.round.faints)
        if not self.is_reader(machine) or added <= 0:
            return
        self._update_round(faints=self._count_battle(self.round.faints, added))
        logging.info(f"一共倒下 {total} 次，还能倒下 {self.lives_left} 次")

    def add_turn(self, machine: str) -> None:
        """machine 在现在这一场又开始了一回合。每台机器各记各的。"""
        self.update_machine(machine, turns=self._count_battle(self.machine(machine).turns))

    def battle_turns(self, index: int) -> int:
        """第 index 场（从 0 开始）打了几回合，取每台机器记的里面最多的。"""
        return max(sum(self.machine(name).turns[index : index + 1]) for name in self.team)

    def _count_battle(self, counts: tuple[int, ...], added: int = 1) -> tuple[int, ...]:
        """counts 是每一场的次数，现在这一场加上 added。"""
        return (*self._battles_before(counts, 0), sum(counts[self.round.wins :]) + added)

    def _battles_before[T](self, values: tuple[T, ...], missing: T) -> tuple[T, ...]:
        """values 是每一场记的，取现在这一场之前的。有哪一场没记过的补上 missing，不然和第几场对不上。"""
        before = values[: self.round.wins]
        return before + (missing,) * (self.round.wins - len(before))

    def add_gift(self, machine: str, gift: ScientistGift) -> None:
        """记下路上的研究员给了哪只、给了谁，写进日志。"""
        if not self.is_reader(machine):
            return
        self._update_round(gifts=(*self.round.gifts, gift))
        logging.info(f"{gift.place} 的研究员把{gift.pokemon}给了{gift.trainer}")

    def save_route(self, machine: str, route: Route | None) -> None:
        """记下这一局的路线图和选的路线，写进日志。不由这台读的 route 是 None。"""
        if route is None or not self.is_reader(machine):
            return
        self.route = route
        self._update_table("route", asdict(route))
        self._log_route(route)

    def _save_swaps(self, swaps: tuple[Swap, ...]) -> None:
        """记下路上依次可以换宝可梦的地方，研究员会给哪只写进日志。"""
        self.swaps = swaps
        self._replace_tables("swaps", map(self._swap_table, swaps))
        scientists = [
            f"{swap.pokemon}（{swap.place}）" for swap in swaps if swap.event == "scientist"
        ]
        if scientists:
            logging.info(f"研究员依次会给：{'、'.join(scientists)}")

    @staticmethod
    def _swap_table(swap: Swap) -> dict[str, Any]:
        """一个 Swap 在文件里的写法：if_skipped 写成一行，是 None 的不写。"""
        table = asdict(swap)
        if swap.taker is None:
            del table["taker"]
        if (teammate := table.pop("if_skipped")) is not None:
            table["if_skipped"] = tomlkit.inline_table()
            table["if_skipped"].update(teammate)
        return table

    def save_starters(self, scores: Mapping[str, float]) -> None:
        """记下首发的分，和已经有的放在一起，分高的在前。没有分的不改。"""
        if not scores:
            return
        merged = {**self.starters, **scores}
        self.starters = dict(sorted(merged.items(), key=lambda item: -item[1]))
        # 整张表重写，才能按分排
        self._delete_table("starters")
        self._update_table("starters", self.starters)

    def _log_route(self, route: Route) -> None:
        """把路线图和选的路线写进日志。"""
        boss = self.round_boss or "不知道是谁"
        boss_type = f"（图上是{route.boss_type}）" if route.boss_type else ""
        logging.info(f"首领{boss}{boss_type}，路线图 {route.map_type}")
        for number, (row, column) in enumerate(zip(route.nodes, route.path, strict=True), start=1):
            names = [self._node_text(node) for node in row]
            names[column] = f"*{names[column]}"
            logging.info(f"第 {number} 层（* 是选的）：{'、'.join(names)}")

    @staticmethod
    def _node_text(node: Node) -> str:
        """节点在日志里的写法：颤弦蝾螈（电/毒，图上是毒）；不知道是哪只的只写图上的属性。"""
        if not node.pokemon:
            return node.shown_type or "没读到"
        shown = f"，图上是{node.shown_type}" if len(node.types) > 1 else ""
        return f"{node.pokemon}（{'/'.join(node.types)}{shown}）"

    def _load(self, settings: Mapping[str, Any]) -> None:
        super()._load(settings)
        if len(self.team) > self.PLAYERS:
            unused = "、".join(self.team[self.PLAYERS :])
            logging.warning(f"team 只用前 {self.PLAYERS} 台机器，{unused} 不用")
            self.team = self.team[: self.PLAYERS]
        self.connection: Connection = self._choice(
            "connection", settings.get("connection", "local"), CONNECTIONS
        )
        # 等几个真人加入，最多等到队伍满
        self.humans = min(
            self._count("humans", settings.get("humans", 0)), self.PLAYERS - len(self.team)
        )
        # 想打哪只首领，中文名，空的是选「不指定」
        self.boss = self._text("boss", settings.get("boss", ""))
        if self.boss:
            self._choice("boss", self.boss, [boss.name for boss in PokemonData().bosses.values()])
        round_, route, record = (
            self._table(settings, table) for table in ("round", "route", "record")
        )
        try:
            if "shinies" in record:
                record["shinies"] = tuple(Shiny(**shiny) for shiny in record["shinies"])
            if "team" in round_:
                round_["team"] = tuple(Member(**member) for member in round_["team"])
            if "gifts" in round_:
                round_["gifts"] = tuple(ScientistGift(**gift) for gift in round_["gifts"])
            self.round = Round(**round_) if round_ else Round(step="", wins=0, started=0.0)
            self.route = self._load_route(route) if route else None
            self.swaps = tuple(map(self._load_swap, settings.get("swaps", ())))
            self.starter_team = tuple(
                Member(**member) for member in settings.get("starter_team", ())
            )
            self.record = Record(**record)
        except (KeyError, TypeError) as error:
            raise RunFileError(f"{self.path} 格式不对：{error}") from None
        self.starters = self._table(settings, "starters")
        # 机器名 → 这台机器自己的数据
        self.machines = {
            machine: self._load_machine(f"machines.{machine}", data)
            for machine, data in self._table(settings, "machines").items()
        }

    @staticmethod
    def _load_route(route: Mapping[str, Any]) -> Route:
        """[route] 里的路线图。"""
        nodes = tuple(
            tuple(Node(**{**node, "types": tuple(node["types"])}) for node in row)
            for row in route["nodes"]
        )
        # 是 None 的不写进文件：不知道 seed 时没有 seed 和 layout，按 seed 算的没有 boss_type
        missing = dict.fromkeys(("seed", "layout", "boss_type"))
        return Route(**{**missing, **route, "nodes": nodes})

    @staticmethod
    def _load_swap(swap: Mapping[str, Any]) -> Swap:
        """一段 [[swaps]]。"""
        if "if_skipped" in swap:
            swap = {**swap, "if_skipped": Teammate(**swap["if_skipped"])}
        return Swap(**swap)

    def _load_machine(self, table: str, data: Any) -> MachineData:
        """[table] 里一台机器自己的数据，没写的用默认值。"""
        known = [field.name for field in fields(MachineData)]
        if not isinstance(data, dict) or not data.keys() <= set(known):
            raise RunFileError(
                f"{self.path} 的 [{table}] 里只能写 {'、'.join(known)}，现在是 {data!r}"
            )
        values = {**asdict(MachineData()), **data}
        for key in ("ore", "boss_ball_count", "pokemon_ball_count"):
            values[key] = self._count(f"{table}.{key}", values[key])
        for key in ("boss_ball", "pokemon_ball"):
            values[key] = self._choice(f"{table}.{key}", values[key], BALLS)
        for key in ("used_pokemon", "turns"):
            values[key] = tuple(values[key])
        return MachineData(**values)
