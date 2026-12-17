"""MapMaxZoom：地图放到最大。"""

from control_switch.clients import Screenshot
from control_switch.types import Rect

from .map import Map


class MapMaxZoom(Map):
    """左上角缩放条的黄色圆钮在最右边。

    打开地图是中间那一档，按一次 ZR 就到最大。圆钮先挪过去，地图约 0.2 秒后才放大完，
    放完之后地图上的图标还会小幅度动，所以要停够 stable_for 秒。
    """

    description = "地图放到最大"
    # 缩放条最右边那一段：只有圆钮在最右边时是黄色。实测最大 0.58，中间那一档 0
    KNOB_AT_MAX: Rect = ((287 / 1280, 154 / 720), (294 / 1280, 170 / 720))
    KNOB_MIN = 0.4
    stable_for = 0.5
    interval = 1.0

    def _check(self, screenshot: Screenshot) -> bool:
        return (
            super()._check(screenshot)
            and screenshot.color_ratio(
                self.KNOB_AT_MAX, (20, 150, 180), (35, 255, 255), label="缩放条圆钮"
            )
            > self.KNOB_MIN
        )
