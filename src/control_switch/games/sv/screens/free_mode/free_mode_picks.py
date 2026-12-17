"""FreeModePicks：自由模式里选签子的列表。"""

from pathlib import Path

from .free_mode import FreeMode


class FreeModePicks(FreeMode):
    """自由模式，左边列表的标题是「三明治签」。"""

    description = "自由模式选签子的列表"
    TEMPLATES = (
        *FreeMode.TEMPLATES,
        (Path(__file__).with_name("free_mode_picks.png"), FreeMode.LIST_TITLE),
    )
