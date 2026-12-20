"""RideInCircles：骑着坐骑转圈，直到蛋要孵出来。"""

from control_switch.flows import Flow

from ..clients import IncubatorSwitch
from ..screens import EggHatching
from ..session import IncubatorSession


class RideInCircles(Flow[IncubatorSession, IncubatorSwitch, None]):
    """左摇杆往前推满、右摇杆往右推满、按住左摇杆（冲刺），原地转圈，直到孵化的对话出来。

    开始前先把摇杆和左摇杆松开一次：上次停脚本时没松开的话，按住的状态会留在机器上。
    不管怎样结束都松开，免得停下以后人还在一直转。一个蛋转了 EggHatching.timeout 秒还没孵出来抛 WaitTimeoutError。
    """

    def run(self) -> None:
        controller = self._switch.controller
        full = controller.STICK_MAX
        self._release()
        try:
            controller.press_stick("LEFT", 0, full)
            controller.press_stick("RIGHT", full, 0)
            controller.press("LSTICK")
            self.wait_for(EggHatching())
        finally:
            self._release()

    def _release(self) -> None:
        controller = self._switch.controller
        controller.release("LSTICK")
        controller.release_stick("RIGHT")
        controller.release_stick("LEFT")
