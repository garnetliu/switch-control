"""HomeMenu：HOME 菜单。"""

from control_switch.clients import Screenshot
from control_switch.types import Point, Rect

from ..screen import Screen


class HomeMenu(Screen):
    """HOME 菜单：下面那排 9 个圆形图标都找得到圆，最左边 Nintendo Switch Online 图标是红色。

    光标在哪、白色还是深色主题都认得出。上面盖着确认框时认不出：确认框的蒙层把红色压暗了。
    """

    # 这个画面是什么：超时的报错和存图时检查过的区域旁边写的说明
    description = "HOME 菜单"
    # 按了 HOME 之后最多看几秒画面，没到 HOME 菜单再按：要比 HOME 菜单出来的时间长，第一下其实生效了还补按会退回游戏
    interval = 2.0
    # 最多等几秒
    timeout = 10.0
    # 9 个圆形图标的圆心，720p 上平常的半径 35 个像素；光标停在哪个上，它放大到半径 40，外面再多一圈半径 45 的框
    ICON_CENTERS: tuple[Point, ...] = (
        (0.2180, 0.7542),
        (0.2883, 0.7542),
        (0.3586, 0.7542),
        (0.4289, 0.7542),
        (0.4992, 0.7542),
        (0.5695, 0.7542),
        (0.6398, 0.7542),
        (0.7102, 0.7542),
        (0.7805, 0.7542),
    )
    # 找圆：半径 33 到 47 个像素都算（平常的、放大的、框都在里面），圆心可以偏 4 个像素（720p）
    ICON_RADIUS = 40 / 720
    ICON_RADIUS_TOLERANCE = 7 / 720
    ICON_CENTER_TOLERANCE = (4 / 1280, 4 / 720)
    # 每个图标找圆的区域：圆心上下左右 55 个像素（720p），放大的框也在里面。横、竖各是画面宽、高的比例
    ICON_AREA_HALF_X = 55 / 1280
    ICON_AREA_HALF_Y = 55 / 720
    # 圆要多完整。实测 HOME 菜单 9 个都在 0.9 以上找得到；盖着确认框时也找得到，靠下面的红色排除
    MIN_PERFECTNESS = 0.9
    # Nintendo Switch Online 图标里、标志左边的一块，颜色固定是红色（色相跨过 0，分两段）
    ONLINE_RED: Rect = ((0.1945, 0.7403), (0.2031, 0.7694))
    RED_LOW = ((0, 200, 200), (5, 255, 255))
    RED_HIGH = ((172, 200, 200), (180, 255, 255))
    MIN_RED = 0.9

    def _check(self, screenshot: Screenshot) -> bool:
        red = screenshot.color_ratio(
            self.ONLINE_RED, *self.RED_LOW, label=self.description
        ) + screenshot.color_ratio(self.ONLINE_RED, *self.RED_HIGH, label=self.description)
        if red < self.MIN_RED:
            return False
        return all(self._has_icon(screenshot, center) for center in self.ICON_CENTERS)

    def _has_icon(self, screenshot: Screenshot, center: Point) -> bool:
        """这个位置找得到图标的圆。"""
        x, y = center
        area: Rect = (
            (x - self.ICON_AREA_HALF_X, y - self.ICON_AREA_HALF_Y),
            (x + self.ICON_AREA_HALF_X, y + self.ICON_AREA_HALF_Y),
        )
        circles = screenshot.find_circles(
            area,
            (
                self.ICON_RADIUS - self.ICON_RADIUS_TOLERANCE,
                self.ICON_RADIUS + self.ICON_RADIUS_TOLERANCE,
            ),
            min_perfectness=self.MIN_PERFECTNESS,
            label=self.description,
        )
        return self._has_circle_at(circles, center, self.ICON_CENTER_TOLERANCE)
