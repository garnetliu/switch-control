"""SandwichBreadHint：做三明治，馅料放完了，手抓着上面那片面包。"""

from pathlib import Path

from ..template_screen import TemplateScreen


class SandwichBreadHint(TemplateScreen):
    """底部的提示是「A 加上面包」。最后一片馅料放下约 1.6 秒后出来，按 A 面包就放下去。"""

    description = "做三明治加上面包"
    TEMPLATES = (
        (
            Path(__file__).with_name("sandwich_bread_hint.png"),
            ((566 / 1280, 677 / 720), (714 / 1280, 707 / 720)),
        ),
    )
    interval = 2.0
