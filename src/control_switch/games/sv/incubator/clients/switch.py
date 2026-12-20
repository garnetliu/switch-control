"""IncubatorSwitch：孵蛋刷闪的一台机器。"""

import threading

from control_switch.clients import MachineLock, Switch

from ..types import Boxes, Mon, TeamType


class IncubatorSwitch(Switch):
    """孵蛋刷闪的一台机器，带着这台孵到哪里了：initialize 读出来，各步骤接着改。"""

    def __init__(self, name: str, lock: MachineLock, cancelled: threading.Event):
        super().__init__(name, lock, cancelled)
        # 当前队伍是孵蛋队伍还是拿蛋的野餐队伍
        self.team = TeamType.FETCH
        # 用到的三个盒子
        self.boxes = Boxes("", "", "")
        # 亲代：initialize 读出来，换亲代后改成新的
        self.parent: Mon | None = None
        # 还要孵的蛋：放蛋的盒子和队伍里的蛋
        self.eggs = 0
        # 队伍里还剩几个蛋：换蛋时数出来，每孵出一个减 1
        self.eggs_in_party = 0
        # 队伍里这一批是从放蛋的盒子哪一列装出来的，孵完放回这一列；队伍里没有装着一列时是 -1
        self.hatch_column = -1
