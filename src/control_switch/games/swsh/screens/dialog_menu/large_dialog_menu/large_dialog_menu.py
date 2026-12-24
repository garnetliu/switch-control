"""LargeDialogMenu：箭头大一圈的菜单。"""

from pathlib import Path

from control_switch.clients import Template

from ..dialog_menu import DialogMenu


class LargeDialogMenu(DialogMenu):
    """和 DialogMenu 一样，只是「>」大一圈。"""

    ARROW = Template(Path(__file__).with_name("large_menu_arrow.png"))
