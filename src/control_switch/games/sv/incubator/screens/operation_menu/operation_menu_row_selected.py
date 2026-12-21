"""OperationMenuRowSelected：盒子操作菜单选中的那一行。"""

from control_switch.clients import Screenshot

from .operation_menu import OperationMenu


class OperationMenuRowSelected(OperationMenu):
    """操作菜单选中的是第 row 行。"""

    # 菜单的光标没有动画，按下去下一张图就动了
    stable_for = 0.0
    # 两下方向键之间
    interval = 0.5

    def __init__(self, col: int, row: int):
        super().__init__(col)
        self.row = row
        self.description = f"操作菜单选中第 {row} 行"

    def _check(self, screenshot: Screenshot) -> bool:
        return self._selected_row(screenshot) == self.row
