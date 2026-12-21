"""CloseSoftwareDialogCloseSelected：「关闭」被选中的关闭软件确认框。"""

from control_switch.clients import Screenshot
from control_switch.types import Rect

from .close_software_dialog import CloseSoftwareDialog


class CloseSoftwareDialogCloseSelected(CloseSoftwareDialog):
    """「关闭」被选中的确认框：是这个确认框，「关闭」四周有青色的框。

    确认框刚出来的那一小会儿还没有选中框，这时按 A 会把确认框取消掉（真机上出现过，画面回到 HOME 菜单）。
    """

    description = "「关闭」被选中的关闭软件确认框"

    # 「关闭」按钮（选中时四周有青色的框）
    CLOSE_BUTTON: Rect = ((0.49, 0.63), (0.81, 0.74))

    def _check(self, screenshot: Screenshot) -> bool:
        return super()._check(screenshot) and (
            screenshot.color_ratio(
                self.CLOSE_BUTTON, (80, 120, 150), (100, 255, 255), label=self.description
            )
            > 0.03
        )
