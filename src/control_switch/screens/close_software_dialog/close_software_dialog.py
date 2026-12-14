"""CloseSoftwareDialog：问要不要关闭软件的确认框。"""

from control_switch.clients import Screenshot
from control_switch.types import Circle, Rect, Segment

from ..screen import Screen


class CloseSoftwareDialog(Screen):
    """问要不要关闭软件的确认框：HOME 菜单上按 Y（切换用户）或者按 X（关闭软件）弹出的那个。

    两个确认框只有文字不一样，认的是框架：面板的边、分隔线、两个按钮的框、左边游戏图标的方框和头像的圆框。
    """

    # 这个画面是什么：超时的报错和存图时检查过的区域旁边写的说明
    description = "关闭软件的确认框"
    # 按了 Y（或 X）之后，隔几秒确认框还没出来就再按一下。
    # HOME 菜单刚出来时按的 Y 会被吞掉（真机上出现过，画面停在 HOME），所以要一直按到确认框出来；
    # 隔得太近，第二下 Y 会落在刚出来的确认框上，把它关掉（真机上出现过，确认框一闪就没了）
    interval = 1.5
    # 最多等几秒
    timeout = 10.0
    # 确认框的框架：面板的四条边、按钮上面的分隔线、两个按钮中间的分隔线、左边游戏图标的方框、头像的圆框
    FRAME_AREA: Rect = ((0.1953, 0.2556), (0.8047, 0.7444))
    FRAME_SEGMENTS: tuple[Segment, ...] = (
        ((0.1984, 0.6361), (0.8016, 0.6361)),
        ((0.5, 0.6361), (0.5, 0.7361)),
    )
    FRAME_BOXES: tuple[Rect, ...] = (
        ((0.1984, 0.2625), (0.8016, 0.7361)),
        ((0.2453, 0.3292), (0.3789, 0.5653)),
    )
    FRAME_CIRCLES: tuple[Circle, ...] = (((0.3125, 0.5556), 0.0333),)
    # 游戏图标里面、两行文字、按钮上的「取消」「关闭」、头像里面会变，不比
    FRAME_IGNORE_BOXES: tuple[Rect, ...] = (
        ((0.2492, 0.3347), (0.3758, 0.5611)),
        ((0.4375, 0.3889), (0.7891, 0.5)),
        ((0.3203, 0.6583), (0.3734, 0.7167)),
        ((0.625, 0.6583), (0.675, 0.7167)),
    )
    FRAME_IGNORE_CIRCLES: tuple[Circle, ...] = (((0.3125, 0.5556), 0.0278),)
    # 框架的找到、干净都要达到多少
    MIN_OVERLAP = 0.95

    def _check(self, screenshot: Screenshot) -> bool:
        found, clean = screenshot.outline_overlap(
            self.FRAME_AREA,
            segments=self.FRAME_SEGMENTS,
            boxes=self.FRAME_BOXES,
            circles=self.FRAME_CIRCLES,
            ignore_boxes=self.FRAME_IGNORE_BOXES,
            ignore_circles=self.FRAME_IGNORE_CIRCLES,
            label=self.description,
        )
        return min(found, clean) >= self.MIN_OVERLAP
