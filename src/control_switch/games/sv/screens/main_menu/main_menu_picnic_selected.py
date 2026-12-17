"""MainMenuPicnicSelected：主菜单，光标在「野餐」上。"""

from control_switch.clients import Screenshot

from .main_menu import MainMenu


class MainMenuPicnicSelected(MainMenu):
    """主菜单，右边第三行「野餐」是黄色的。"""

    description = "主菜单选着野餐"
    stable_for = 0.0
    # 按一下十字键之后多看一会儿再补按：截图慢一拍时补按会多走一格，要转一整圈回来
    interval = 0.6
    PICNIC_ROW = 2

    def _check(self, screenshot: Screenshot) -> bool:
        return (
            super()._check(screenshot)
            and screenshot.color_ratio(
                self.RIGHT_PLACES[self.PICNIC_ROW],
                (20, 150, 180),
                (35, 255, 255),
                label="野餐那一行",
            )
            > self.CURSOR_MIN
        )
