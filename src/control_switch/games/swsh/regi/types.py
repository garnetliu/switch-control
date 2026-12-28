"""神柱刷闪自己的类型。"""

from typing import NamedTuple

from control_switch.types import Rect


class Blob(NamedTuple):
    """截图上连成一片的一块亮的地方。

    rect 是外接框，width、height 是外接框的宽高，都占画面高度的比例，可以直接比长短。
    corners 是把最外面的点连起来有几个角，fill 是这一块占连起来的形状的多少：边往里凹的占不满。
    """

    rect: Rect
    width: float
    height: float
    corners: int
    fill: float
