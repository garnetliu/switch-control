"""DialogNextPage：右下角有翻页三角的对话框。"""

from control_switch.clients import Screenshot
from control_switch.types import Rect

from .dialog import Dialog


class DialogNextPage(Dialog):
    """字出完了，右下角有翻页的小三角（▽），按 A 或 B 能往下翻；没有选择框。"""

    description = "右下角有翻页三角的对话框"
    # 存档要写一会儿，存完的对话最多等几秒
    timeout = 30.0
    # 翻页的小三角：白色像素占比超过 TRIANGLE_MIN
    TRIANGLE: Rect = ((0.705, 0.845), (0.745, 0.900))
    TRIANGLE_MIN = 0.03

    def _check(self, screenshot: Screenshot) -> bool:
        return (
            super()._check(screenshot)
            and screenshot.color_ratio(self.TRIANGLE, (0, 0, 200), (180, 60, 255), label="翻页三角")
            > self.TRIANGLE_MIN
            and not self._has_choice_arrow(screenshot)
        )
