"""CloseSoftwareDialogGone：关闭软件的确认框离开。"""

from control_switch.clients import Screenshot

from .close_software_dialog import CloseSoftwareDialog


class CloseSoftwareDialogGone(CloseSoftwareDialog):
    """确认框不见了：在确认框上按 HOME 关掉它。"""

    description = "关闭软件的确认框离开"

    # 按了 HOME 之后最多看几秒画面，确认框还在就再按
    interval = 2.0

    def _check(self, screenshot: Screenshot) -> bool:
        return not super()._check(screenshot)
