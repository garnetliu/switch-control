"""RecipeList：做料理的食谱模式，选食谱的列表。"""

from pathlib import Path

from ..template_screen import TemplateScreen


class RecipeList(TemplateScreen):
    """右上角的横幅是「选择想做的食谱吧！」。左上角的标题「食谱模式」和自由模式的「自由模式」比不出差别，不用。"""

    description = "食谱模式"
    TEMPLATES = (
        (
            Path(__file__).with_name("recipe_list.png"),
            ((918 / 1280, 30 / 720), (1252 / 1280, 76 / 720)),
        ),
    )
    interval = 2.0
