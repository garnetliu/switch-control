"""ForkCursorGone：岔路口选好了路。"""

from control_switch.clients import Screenshot

from ...types import MapType
from .fork_cursor import ForkCursor


class ForkCursorGone(ForkCursor):
    """岔路口的箭头没有了：按 A 选好了，或者倒计时到了。"""

    # 偶尔一张图认不出来不算
    stable_count = 3
    # 按 A 之后，实测半秒左右箭头才没有
    interval = 1.0

    def __init__(self, map_type: MapType, start: tuple[int, int]):
        super().__init__(map_type, start)
        self.description = "岔路口选好了路"

    def _check(self, screenshot: Screenshot) -> bool:
        return not super()._check(screenshot)
