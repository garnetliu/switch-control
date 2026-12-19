"""MainMenuBoxSelected：主菜单，光标在「盒子」上。"""

from .main_menu_row_selected import MainMenuRowSelected


class MainMenuBoxSelected(MainMenuRowSelected):
    """主菜单，右边第二行「盒子」是黄色的。"""

    description = "主菜单选着盒子"
    ROW = 1
