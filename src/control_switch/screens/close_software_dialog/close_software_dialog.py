"""CloseSoftwareDialog：问要不要关闭软件的确认框。"""

from control_switch.clients import Screenshot
from control_switch.types import Circle, Rect

from ..screen import Screen


class CloseSoftwareDialog(Screen):
    """问要不要关闭软件的确认框：HOME 菜单上按 Y（切换用户）或者按 X（关闭软件）弹出的那个。

    两个确认框只有文字不一样，认的是框架：面板分隔线以上那块方框，和左边游戏图标下面头像的圆框。
    """

    # 这个画面是什么：超时的报错和存图时检查过的区域旁边写的说明
    description = "关闭软件的确认框"
    # 按了 Y（或 X）之后，隔几秒确认框还没出来就再按一下。
    # HOME 菜单刚出来时按的 Y 会被吞掉（真机上出现过，画面停在 HOME），所以要一直按到确认框出来；
    # 隔得太近，第二下 Y 会落在刚出来的确认框上，把它关掉（真机上出现过，确认框一闪就没了）
    interval = 1.5
    # 最多等几秒
    timeout = 10.0
    # 面板分隔线以上那块（下面是两个按钮）。整个面板被分隔线切成了几块，取不出整个面板的方框
    UPPER_PANEL: Rect = ((0.1984, 0.2625), (0.8016, 0.6361))
    # 上半块的重合度要到多少。实测确认框 0.946 以上（深色主题最低），「正在关闭……」的框 0.739，别的画面 0.41 以下
    MIN_PANEL_OVERLAP = 0.85
    # 头像的圆框：720p 上半径 24 个像素
    AVATAR: Circle = ((0.3125, 0.5556), 0.0333)
    # 找圆的区域：圆心上下左右 50 个像素（720p）
    AVATAR_AREA: Rect = ((0.2734, 0.4861), (0.3516, 0.6250))
    # 半径可以差 4 个像素，圆心可以偏 4 个像素（720p）
    AVATAR_RADIUS_TOLERANCE = 4 / 720
    AVATAR_CENTER_TOLERANCE = (4 / 1280, 4 / 720)
    # 圆要多完整。实测确认框（白色、深色主题，Y、X 两种）0.8 以上，别的画面 0.5 也找不到
    MIN_PERFECTNESS = 0.6

    def _check(self, screenshot: Screenshot) -> bool:
        if (
            screenshot.rectangle_overlap(self.UPPER_PANEL, label=self.description)
            < self.MIN_PANEL_OVERLAP
        ):
            return False
        center, radius = self.AVATAR
        circles = screenshot.find_circles(
            self.AVATAR_AREA,
            (radius - self.AVATAR_RADIUS_TOLERANCE, radius + self.AVATAR_RADIUS_TOLERANCE),
            min_perfectness=self.MIN_PERFECTNESS,
            label=self.description,
        )
        return self._has_circle_at(circles, center, self.AVATAR_CENTER_TOLERANCE)
