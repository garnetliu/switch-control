"""MenuCursorMoved：菜单的箭头移到了别的项。"""

from control_switch.clients import Screenshot

from ..screen import Screen
from .menu import Menu


class MenuCursorMoved(Screen):
    """menu 认得出来，并且箭头不在第 last 项上；last 是 None 时认得出来就算。

    不继承具体的菜单：具体的菜单构造时要参数（比如操作菜单要格子的列），公用的流程建不了它们的子类，
    所以收菜单对象，用它判断。等多久照 menu 的 timeout，多久补按照 menu 的 move_interval。
    """

    def __init__(self, menu: Menu, last: int | None):
        super().__init__()
        self._menu = menu
        self._last = last
        self.description = f"{menu.description}的箭头移动"
        self.timeout = menu.timeout
        self.interval = menu.move_interval

    def cursor(self) -> int:
        """认出来的那张图上箭头在第几项。"""
        return self._menu.cursor()

    def _check(self, screenshot: Screenshot) -> bool:
        return self._menu.matches(screenshot) and self._menu.cursor() != self._last
