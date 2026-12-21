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
        # 现在要孵放蛋的盒子哪一列：装进队伍、孵完放回这一列之后加 1，hatch 结束改回 0
        self.hatch_column = 0
        # 这次运行存过档没有：没存过时重启回到的是运行之前的存档，队伍和盒子不知道是什么样，release 不能重启回档
        self.saved = False
