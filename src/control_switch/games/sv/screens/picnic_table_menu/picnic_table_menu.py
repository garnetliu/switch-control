"""PicnicTableMenu：野餐时对着桌子按 A 出来的菜单，选着「做料理」。"""

from pathlib import Path

from ..template_screen import TemplateScreen


class PicnicTableMenu(TemplateScreen):
    """右边的菜单，「做料理」那一行是黄色的。

    一起出来的「是野餐组合！」那句对话还在打字时，按 A 只把字打完，菜单不动，要再按。
    """

    description = "桌子的菜单选着做料理"
    TEMPLATES = (
        (
            Path(__file__).with_name("table_menu_cook.png"),
            ((948 / 1280, 240 / 720), (1158 / 1280, 290 / 720)),
        ),
    )
    interval = 1.5
