"""FreeModeCondiments：自由模式里调味料的列表。"""

from pathlib import Path

from .free_mode import FreeMode


class FreeModeCondiments(FreeMode):
    """自由模式，左边列表的标题是「调味料」。"""

    description = "自由模式调味料的列表"
    TEMPLATES = (
        *FreeMode.TEMPLATES,
        (Path(__file__).with_name("free_mode_condiments.png"), FreeMode.LIST_TITLE),
    )
