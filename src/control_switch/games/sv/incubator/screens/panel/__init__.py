"""盒子画面右边的面板：有没有面板，按加号切出的几页，各自能读的东西。"""

from .panel import Panel
from .panel_ability import PanelAbility
from .panel_egg import PanelEgg
from .panel_nature import PanelNature

__all__ = [
    "Panel",
    "PanelAbility",
    "PanelEgg",
    "PanelNature",
]
