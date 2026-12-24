"""SharedData：所有机器共用的数据有哪些。"""

import threading
from collections.abc import Mapping

from ..types import MachineData, Record, Round, Route
from .shared_value import SharedValue


class SharedData:
    """所有机器共用的数据，一次运行只有一个，一份数据一个字段。

    round、route、record、machines 也记在 main.toml 里，下次启动接着用；改它们要用 MaxLairSession 的方法，两边一起改。
    """

    def __init__(
        self,
        team: tuple[str, ...],
        cancelled: threading.Event,
        *,
        unfinished_round: Round | None,
        route: Route | None,
        record: Record | None,
        machines: Mapping[str, MachineData],
    ):
        """team 是这次运行的机器，第一台是房主，cancelled 是叫停的信号，其余是启动时 main.toml 里的。"""
        self.team = team
        # 能读内存的机器（破解的），每台开始跑的时候自己记
        self.hacked: set[str] = set()
        # 等所有机器都到了再一起往下走，每台都要调一次 wait；叫停时打断，在等的线程抛 BrokenBarrierError
        self.all_ready = threading.Barrier(len(team))
        # 这一局组队用的密码，8 位数字，房主开房间时定
        self.link_code = ""
        # 这一局每台机器的极矿石数量
        self.ore: SharedValue[int] = SharedValue("极矿石的数量", cancelled)
        # 这一局房主在菜单里选的神兽，中文名，空的是「不指定」。和 main.toml 里想打的可能不一样
        self.chosen_boss = ""
        # 这一局实际打的首领，中文名，PlanRound 算好；空的是选了「不指定」、不知道是谁
        self.boss: SharedValue[str] = SharedValue("这一局的首领", cancelled)
        # 上次没打完的那一局，没有是 None。启动后不变：几台机器启动有快有慢，慢的那台看的时候，
        # round 可能已经是新的一局
        self.unfinished_round = unfinished_round
        # 正在打的这一局
        self.round = unfinished_round
        # 这一局的路线图和选的路线，还不知道是 None
        self.route = route
        # 战绩，一局都没开始过是 None
        self.record = record
        # 机器名 → 这台机器自己的数据
        self.machines = dict(machines)

    def machine(self, name: str) -> MachineData:
        """机器 name 自己的数据，什么都没记过的是空的。"""
        return self.machines.get(name, MachineData())
