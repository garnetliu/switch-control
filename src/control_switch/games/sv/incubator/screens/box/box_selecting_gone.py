"""BoxSelectingGone：退出了盒子的选择模式。"""

from control_switch.clients import Screenshot

from .box_selecting import BoxSelecting


class BoxSelectingGone(BoxSelecting):
    """底栏中间的按键提示又出来了。"""

    description = "退出盒子的选择模式"
    # 放下后有一段动画，这段时间底栏还是选择模式的样子；隔 0.3 秒就补按会多按一下 A，
    # 动画完了这一下会打开宝可梦的操作菜单，所以隔 1 秒才补按
    interval = 1.0

    def _check(self, screenshot: Screenshot) -> bool:
        return not self._selecting(screenshot)
