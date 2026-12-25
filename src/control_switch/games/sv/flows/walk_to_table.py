"""WalkToTable：开好野餐后走到桌子前。"""

from control_switch.clients import RunFile, Switch
from control_switch.config import BaseConfig
from control_switch.flows import Flow
from control_switch.session import Session


class WalkToTable(Flow[Session[BaseConfig, RunFile], Switch, None]):
    """从野餐开始的位置往前走一点到桌子前，走到了按 A 就是桌子的菜单。要从 OpenPicnic 开好、桌子摆好的野餐开始。"""

    # 往前走几秒
    WALK_SECONDS = 0.24

    def run(self) -> None:
        controller = self._switch.controller
        controller.stick("LEFT", 0, controller.STICK_MAX, self.WALK_SECONDS)
