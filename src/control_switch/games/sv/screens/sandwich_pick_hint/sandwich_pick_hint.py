"""SandwichPickHint：做三明治，面包放好了，要插签子。"""

from pathlib import Path

from ..template_screen import TemplateScreen


class SandwichPickHint(TemplateScreen):
    """底部的提示是「A 插三明治签」。按 A 插好之后自己放吃的动画，最后出结果画面。"""

    description = "做三明治插签子"
    TEMPLATES = (
        (
            Path(__file__).with_name("sandwich_pick_hint.png"),
            ((566 / 1280, 677 / 720), (714 / 1280, 707 / 720)),
        ),
    )
    interval = 2.0
