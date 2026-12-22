"""StartPicnic：去野餐，把镜头转到人身后。"""

from control_switch.flows import Flow
from control_switch.games.sv.flows import GoToPicnic

from ..clients import IncubatorSwitch
from ..session import IncubatorSession


class StartPicnic(Flow[IncubatorSession, IncubatorSwitch, None]):
    """去野餐（已经在野餐里就不重开），按 L 把镜头转到人身后：人对着桌子，往前推才走得到桌子。"""

    # 按 L 后等镜头转完几秒
    CAMERA_WAIT = 0.72

    def run(self) -> None:
        GoToPicnic(self._sw, self._switch).run()
        self._switch.controller.click("L", self.CAMERA_WAIT)
