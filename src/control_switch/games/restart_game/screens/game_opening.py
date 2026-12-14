"""GameOpening：开机后的彩色画面。"""

from control_switch.clients import Screenshot
from control_switch.screens import Screen


class GameOpening(Screen):
    """开场的彩色画面。"""

    # 这个画面是什么：超时的报错和存图时检查过的区域旁边写的说明
    description = "开场的彩色画面"
    # 选了用户后等开场的彩色画面最多几秒
    timeout = 60.0

    def _check(self, screenshot: Screenshot) -> bool:
        """画面是彩色的：鲜艳的像素（饱和度、亮度都不低）至少占 30%。

        实测占比：开机 logo 和黑屏 0，选用户的界面 0.08，HOME 0.21，开场动画、标题画面和游戏里都在 0.32 以上。
        """
        min_ratio = 0.3
        ratio = screenshot.color_ratio(
            ((0, 0), (1, 1)), (0, 100, 60), (180, 255, 255), label=self.description
        )
        return ratio >= min_ratio
