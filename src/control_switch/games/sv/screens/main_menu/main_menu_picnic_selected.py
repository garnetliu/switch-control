"""MainMenuPicnicSelected：主菜单，光标在「野餐」上。"""

from .main_menu_row_selected import MainMenuRowSelected


class MainMenuPicnicSelected(MainMenuRowSelected):
    """主菜单，右边第三行「野餐」是黄色的。"""

    description = "主菜单选着野餐"
    ROW = 2
