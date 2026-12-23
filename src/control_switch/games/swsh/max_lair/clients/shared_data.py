"""SharedData：所有机器共用的数据有哪些。"""

import threading
from collections.abc import Mapping

from ..types import Game, Items, KeepPath, Record, Round
from .shared_value import SharedValue


class SharedData:
    """所有机器共用的数据，一次运行只有一个，一份数据一个字段。

    SharedValue 的字段是读到了发给每台机器的，都取走就清空；其余的字段一直留着，也记在 main.toml 里，
    下次启动接着用。
    """

    def __init__(
        self,
        machine_count: int,
        cancelled: threading.Event,
        *,
        unfinished_round: Round | None,
        keep_path: KeepPath | None,
        record: Record | None,
        items: Mapping[str, Items],
    ):
        """machine_count 是这次运行有几台机器，cancelled 是叫停的信号，其余是启动时 main.toml 里的。"""
        self.game: SharedValue[Game, Game] = SharedValue("开着的游戏", machine_count, cancelled)
        # 上次没打完的那一局，没有是 None。启动后不变：几台机器启动有快有慢，慢的那台看的时候，
        # round 可能已经是新的一局
        self.unfinished_round = unfinished_round
        # 正在打的这一局
        self.round = unfinished_round
        # 锁定的那张图，没有锁定是 None
        self.keep_path = keep_path
        # 战绩，一局都没打完过是 None
        self.record = record
        # 机器名 → 这台机器的极矿石和球
        self.items = dict(items)
