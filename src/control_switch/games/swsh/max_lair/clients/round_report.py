"""RoundReport：打完一局的战报。"""

import time
from collections.abc import Callable

from ..types import TYPE_NAMES
from .pokemon_data import PokemonData
from .run_file import MaxLairRunFile


class RoundReport:
    """把这一局写成文字，所有机器写在一份里。要在 finish_round 之后写，局数、胜率才算上这一局。

    机器不写名字，按队伍里的顺序叫一号、二号……（一号是房主），只在第一行写明各是哪台：
    名字长短不一样，用半角空格补不齐，Discord 里一个汉字也不等于两个半角空格那么宽。
    分机器写的地方一台一行，第二行起前面用全角空格补，和上一行对齐。

    第 N 轮战报（一号 living，二号 lite）：
    胜/负，倒下 X 次，Y 分钟，抓到 n/4，总胜率 P；输了但是还能倒下的是回合用完了，写成「负（超回合）」
    路线：A → B → C
    首发：每台机器的首发（打首领的分）
    逐关：每一关抓到、团灭还是超回合，对手和属性；没打的关不写。
    下面各另起一行，和「抓到」对齐：抓到的每台机器写是闪光还是非闪、星星那一块有颜色的占百分之多少；这一关有倒下的写倒下几次
    处理：每台机器怎么处理抓到的。一只闪光带走；不止一只停下来等人选；没有闪光不带走，
    一只都没抓到另外写明；要重启游戏保留路线的在后面加一句
    锁定：下一局用不用 keep path 和原因
    剩余：每台机器的极矿石和球的数量
    """

    # 每一关的名字，都是三个汉字那么宽
    _STAGES = ("第一关", "第二关", "第三关", "首\u3000领")
    # 队伍里第几台机器叫什么
    _NUMBERS = ("一号", "二号", "三号", "四号")
    # 全角空格，和一个汉字一样宽
    _WIDE = "\u3000"
    # 闪光、倒下那几行前面空多少，和上一行的「抓到」对齐：开头 2 格、关的名字三个汉字、后面 1 格
    _BLANK = f"  {_WIDE * 3} "

    def __init__(self, run_file: MaxLairRunFile, data: PokemonData):
        self._run_file = run_file
        self._data = data
        self._round = run_file.round
        self._record = run_file.record
        # 机器名 → 叫几号
        self._numbers = dict(zip(run_file.team, self._NUMBERS, strict=False))

    def text(self) -> str:
        """整份战报。"""
        machines = "，".join(f"{number} {name}" for name, number in self._numbers.items())
        return "\n".join(
            (
                f"第 {len(self._record.results)} 轮战报（{machines}）：",
                self._summary(),
                f"路线：{' → '.join(self._route())}",
                *self._each("首发", self._starter),
                "逐关：",
                *self._stages(),
                *self._each("处理", self._outcome),
                f"锁定：{self._run_file.keep_path_reason}",
                *self._each("剩余", self._items),
            )
        )

    def _each(self, title: str, text: Callable[[str], str]) -> list[str]:
        """分机器写的一项：一台一行，第一行前面是「title：」，后面的行用全角空格空出一样宽。"""
        starts = [f"{title}：", *[self._WIDE * (len(title) + 1)] * (len(self._numbers) - 1)]
        return [
            f"{start}{number} {text(machine)}"
            for start, (machine, number) in zip(starts, self._numbers.items(), strict=True)
        ]

    def _summary(self) -> str:
        """胜负、倒下几次、几分钟、抓到几只、总胜率。"""
        run_file, results = self._run_file, self._record.results
        # 输了但是还能倒下的，是回合用完了
        lost = "负（超回合）" if run_file.lives_left > 0 else "负"
        minutes = (time.time() - self._round.started) / 60
        rate = results.count(True) / len(results)
        return (
            f"{'胜' if run_file.won else lost}，"
            f"倒下 {sum(self._round.faints)} 次，{minutes:.1f} 分钟，"
            f"抓到 {len(self._round.caught)}/{run_file.BOSS_WINS + 1}，总胜率 {rate:.0%}"
        )

    def _route(self) -> list[str]:
        """选的路线上的三只，不知道是哪只的写图上的属性。"""
        route = self._run_file.chosen_route
        nodes = [row[column] for row, column in zip(route.nodes, route.path, strict=True)]
        return [node.pokemon or node.shown_type or "没读到" for node in nodes]

    def _starter(self, machine: str) -> str:
        """machine 的首发和它的分。"""
        starter = "".join(self._run_file.machine(machine).used_pokemon[:1]) or "不知道"
        score = self._run_file.starters.get(starter)
        return starter + ("" if score is None else f"（{score:.2f} 分）")

    def _stages(self) -> list[str]:
        """打过的每一关。"""
        round_ = self._round
        lost = "团灭" if self._run_file.lives_left == 0 else "超回合"
        lines = []
        # 已经写到抓到的第几只，从 0 开始
        caught_index = 0
        for index, opponent in enumerate(round_.opponents):
            is_caught = opponent in round_.caught[caught_index : caught_index + 1]
            if index >= round_.wins:
                result = lost
            else:
                result = "抓到" if is_caught else "没抓"
            lines.append(f"  {self._STAGES[index]} {result} {opponent}{self._types(opponent)}")
            if is_caught:
                lines += self._checks(caught_index)
                caught_index += 1
            faints = sum(round_.faints[index : index + 1])
            if faints:
                lines.append(f"{self._BLANK}倒下 {faints} 次")
        return lines

    def _checks(self, index: int) -> list[str]:
        """抓到的第 index 只（从 0 开始），每台机器查出来是不是闪光，一台一行。没查的那台不写。"""
        lines = []
        for machine, number in self._numbers.items():
            for caught in self._run_file.shiny_checks.get(machine, ())[index : index + 1]:
                shiny = "闪光" if caught.is_shiny else "非闪"
                lines.append(f"{self._BLANK}{number} {shiny}（{caught.star_ratio * 100:05.2f}）")
        return lines

    def _outcome(self, machine: str) -> str:
        """machine 怎么处理抓到的。"""
        run_file = self._run_file
        checks = run_file.shiny_checks.get(machine, ())
        shinies = [number for number, pokemon in enumerate(checks, start=1) if pokemon.is_shiny]
        numbers = "、".join(map(str, shinies))
        if len(shinies) == 1:
            return f"带走第 {numbers} 只闪光"
        if shinies:
            return f"有 {len(shinies)} 只闪光（第 {numbers} 只），停下来等人选"
        outcome = "不带走" if checks else "一只都没抓到"
        # 下一局用 keep path 的，只有房主重启
        if self._record.keep_path and run_file.is_host(machine):
            outcome += "，重启游戏保留路线"
        return outcome

    def _types(self, name: str) -> str:
        """中文名是 name 的宝可梦的属性，写成「（水/地面）」，没认出来的是空的。"""
        name_id = self._data.find_rental(name) or self._data.find_boss(name)
        if name_id is None:
            return ""
        types = (TYPE_NAMES[type_id] for type_id in self._data.pokemon(name_id).type_ids)
        return f"（{'/'.join(types)}）"

    def _items(self, machine: str) -> str:
        """machine 还有多少极矿石和球。"""
        data = self._run_file.machine(machine)
        balls = (f"{ball} {count} 个" for ball, count in data.balls)
        return f"极矿石 {data.ore} 个，{'，'.join(balls)}"
