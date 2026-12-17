"""FreeModeFillings：自由模式里馅料的列表。"""

from pathlib import Path

from .free_mode import FreeMode


class FreeModeFillings(FreeMode):
    """自由模式，左边列表的标题是「馅料」。"""

    description = "自由模式馅料的列表"
    TEMPLATES = (
        *FreeMode.TEMPLATES,
        (Path(__file__).with_name("free_mode_fillings.png"), FreeMode.LIST_TITLE),
    )
