"""GoToHatchingSpot：飞到零之大门，骑上坐骑走到下面的空地。"""

import logging

from control_switch.flows import Flow
from control_switch.games.sv.screens import Map, Overworld
from control_switch.screens import BlackScreen

from ..clients import IncubatorSwitch
from ..session import IncubatorSession


class GoToHatchingSpot(Flow[IncubatorSession, IncubatorSwitch, None]):
    """人要在零区里、在野外。按 Y 打开地图，地图的光标停在离人最近的零之大门飞行点上，一直按 A（飞翔、是）直到黑屏，
    等落地回到野外；再骑上坐骑，往左后方推摇杆让人正对平台出去的路，按 L 把镜头转到人面对的方向，往前走下平台，
    停在平台下面的空地上转圈。
    """

    # 往左后方推多久、推完等多久
    TURN_HOLD = 0.4
    TURN_WAIT = 0.4
    # 骑上坐骑的动画几秒
    MOUNT_WAIT = 0.8
    # 按 L 转镜头的动画几秒
    CAMERA_WAIT = 0.72
    # 往前走几秒下平台
    WALK_HOLD = 1.0

    def run(self) -> None:
        logging.info("飞到零之大门")
        controller = self._switch.controller
        full = controller.STICK_MAX
        self.press_until(lambda: controller.click("Y", 0), Map())
        self.press_until(lambda: controller.click("A", 0), BlackScreen())
        self.wait_for(Overworld())
        controller.click("PLUS", self.MOUNT_WAIT)
        controller.stick("LEFT", -full, -full, self.TURN_HOLD)
        self._sw.pause(self.TURN_WAIT)
        controller.click("L", self.CAMERA_WAIT)
        controller.stick("LEFT", 0, full, self.WALK_HOLD)
