"""孵蛋刷闪用的 Session：带着孵蛋过程中的状态。"""

from control_switch.clients import Log
from control_switch.device import Devices
from control_switch.games.sv.session import SvSession

from .config import IncubatorConfig
from .types import Boxes, TeamType


class IncubatorSession(SvSession):
    """步骤里用 sw.config、sw.parent_matched 等取。"""

    config: IncubatorConfig
    CONFIG = IncubatorConfig

    def __init__(self, switch: str, devices: Devices, log: Log):
        super().__init__(IncubatorConfig(), switch, devices, log)
        # 当前队伍是孵蛋还是拿蛋、亲代和 iv_target 一样的项数（同 Mon.matched），initialize 读出来
        self.team_type = TeamType.FETCH
        self.parent_matched: tuple[int, int, int] = (0, 0, 0)
        # 用到的三个盒子：锚点、放蛋的、放留下来的，initialize 找出来
        self.boxes = Boxes(-1, -1, -1)
        # 现在有几个蛋，initialize 数出来：拿蛋时是放蛋的盒子里的蛋（还差 max_eggs 减它），
        # 孵蛋时是放蛋的盒子和队伍里的蛋（就是还要孵的数）
        self.eggs = 0
        # 队伍里还剩几个蛋：换蛋时数出来，每孵出一个减 1
        self.eggs_in_party = 0
        # 队伍里这一批是从放蛋的盒子哪一列装出来的，孵完放回这一列；队伍里没有装着一列时是 -1
        self.hatch_column = -1
        # 开了几次野餐，写日志用
        self.picnics = 0
