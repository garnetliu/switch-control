"""MainMenuRowSelected：主菜单，光标在右边某一行上。"""

from control_switch.clients import Screenshot

from .main_menu import MainMenu


class MainMenuRowSelected(MainMenu):
    """主菜单，右边第 ROW 行（从 0 数）是黄色的。子类写 ROW 和 description。"""

    stable_for = 0.0
    # 按一下十字键之后多看一会儿再补按：截图慢一拍时补按会多走一格，要转一整圈回来
    interval = 0.6
    ROW: int

    def _check(self, screenshot: Screenshot) -> bool:
        return (
            super()._check(screenshot)
            and screenshot.color_ratio(
                self.RIGHT_PLACES[self.ROW],
                (20, 150, 180),
                (35, 255, 255),
                label=self.description,
            )
            > self.CURSOR_MIN
        )
