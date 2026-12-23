"""SharedData：所有机器共用的数据有哪些。"""

import threading

from ..types import Game
from .shared_value import SharedValue


class SharedData:
    """所有机器共用的数据，一次运行只有一个，一份数据一个字段。"""

    def __init__(self, machine_count: int, cancelled: threading.Event):
        """machine_count 是这次运行有几台机器，cancelled 是叫停的信号。"""
        self.game: SharedValue[Game, Game] = SharedValue("开着的游戏", machine_count, cancelled)
