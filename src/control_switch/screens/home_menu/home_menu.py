"""HomeMenu：HOME 菜单。"""

from functools import cache

from control_switch.clients import Screenshot
from control_switch.types import Circle, Rect

from ..screen import Screen


class HomeMenu(Screen):
    """HOME 菜单：下面那排圆形图标的轮廓对得上，最左边 Nintendo Switch Online 图标是红色。

    光标在哪、白色还是深色主题都认得出。上面盖着确认框时认不出：确认框的蒙层把红色压暗了。
    """

    # 这个画面是什么：超时的报错和存图时检查过的区域旁边写的说明
    description = "HOME 菜单"
    # 按了 HOME 之后最多看几秒画面，没到 HOME 菜单再按：要比 HOME 菜单出来的时间长，第一下其实生效了还补按会退回游戏
    interval = 2.0
    # 最多等几秒
    timeout = 10.0
    # 比轮廓的区域：下面那排 9 个圆形图标和被选中时放大的框都在里面
    ICONS_AREA: Rect = ((0.1859, 0.6861), (0.8203, 0.8333))
    # 9 个圆形图标，半径 720p 上 35 个像素
    ICONS: tuple[Circle, ...] = (
        ((0.2180, 0.7542), 0.0486),
        ((0.2883, 0.7542), 0.0486),
        ((0.3586, 0.7542), 0.0486),
        ((0.4289, 0.7542), 0.0486),
        ((0.4992, 0.7542), 0.0486),
        ((0.5695, 0.7542), 0.0486),
        ((0.6398, 0.7542), 0.0486),
        ((0.7102, 0.7542), 0.0486),
        ((0.7805, 0.7542), 0.0486),
    )
    # 轮廓的找到、干净都要达到多少
    MIN_OVERLAP = 0.95
    # 光标停在某个图标上时，它放大到半径 40，外面再多一圈半径 45 的框（见 _icon_circles）
    SELECTED_RADIUS = 40 / 720
    SELECTED_FRAME_RADIUS = 45 / 720
    # 不比的地方：圆里的图案（半径 27 像素以内）、右上角的通知小点（有时有、有时没有）
    ICONS_IGNORE: tuple[Circle, ...] = (
        ((0.2180, 0.7542), 0.0375),
        ((0.2883, 0.7542), 0.0375),
        ((0.3586, 0.7542), 0.0375),
        ((0.4289, 0.7542), 0.0375),
        ((0.4992, 0.7542), 0.0375),
        ((0.5695, 0.7542), 0.0375),
        ((0.6398, 0.7542), 0.0375),
        ((0.7102, 0.7542), 0.0375),
        ((0.7805, 0.7542), 0.0375),
        ((0.2430, 0.7098), 0.0111),
        ((0.3133, 0.7098), 0.0111),
        ((0.3836, 0.7098), 0.0111),
        ((0.4539, 0.7098), 0.0111),
        ((0.5242, 0.7098), 0.0111),
        ((0.5945, 0.7098), 0.0111),
        ((0.6648, 0.7098), 0.0111),
        ((0.7352, 0.7098), 0.0111),
        ((0.8055, 0.7098), 0.0111),
    )
    # Nintendo Switch Online 图标里、标志左边的一块，颜色固定是红色（色相跨过 0，分两段）
    ONLINE_RED: Rect = ((0.1945, 0.7403), (0.2031, 0.7694))
    RED_LOW = ((0, 200, 200), (5, 255, 255))
    RED_HIGH = ((172, 200, 200), (180, 255, 255))
    MIN_RED = 0.9

    @classmethod
    @cache
    def _icon_circles(cls) -> tuple[tuple[Circle, ...], ...]:
        """下面那排图标的 10 种样子：没有图标被选中，或者第 1 到第 9 个被选中（光标停在上面）。

        被选中的只能有一个，它画成放大的圆加外面一圈框，其余的是平常的圆。
        """
        variants = [cls.ICONS]
        for selected, (center, _) in enumerate(cls.ICONS):
            others = cls.ICONS[:selected] + cls.ICONS[selected + 1 :]
            variants.append(
                others + ((center, cls.SELECTED_RADIUS), (center, cls.SELECTED_FRAME_RADIUS))
            )
        return tuple(variants)

    def _check(self, screenshot: Screenshot) -> bool:
        red = screenshot.color_ratio(
            self.ONLINE_RED, *self.RED_LOW, label=self.description
        ) + screenshot.color_ratio(self.ONLINE_RED, *self.RED_HIGH, label=self.description)
        if red < self.MIN_RED:
            return False
        return any(
            min(
                screenshot.outline_overlap(
                    self.ICONS_AREA,
                    circles=circles,
                    ignore_circles=self.ICONS_IGNORE,
                    label=self.description,
                )
            )
            >= self.MIN_OVERLAP
            for circles in self._icon_circles()
        )
