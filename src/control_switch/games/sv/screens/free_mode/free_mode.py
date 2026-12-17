"""FreeMode：做料理的自由模式，自己挑馅料、调味料、签子。"""

from pathlib import Path

from ..template_screen import TemplateScreen


class FreeMode(TemplateScreen):
    """右上角的横幅是「自由发挥吧！」。左边的列表是馅料、调味料、签子里的哪一个，由子类再认。"""

    description = "自由模式"
    TEMPLATES = (
        (
            Path(__file__).with_name("free_mode.png"),
            ((1040 / 1280, 30 / 720), (1252 / 1280, 76 / 720)),
        ),
    )
    # 食谱模式的横幅也有「吧！」，和这块比得 0.89
    MIN_SIMILARITY = 0.95
    interval = 2.0

    # 左边列表的标题（馅料、调味料、三明治签）
    LIST_TITLE = ((55 / 1280, 72 / 720), (200 / 1280, 106 / 720))
