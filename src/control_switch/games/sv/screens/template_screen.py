"""TemplateScreen：按截图上裁下来的几块图认的画面。"""

from functools import cache
from pathlib import Path

from control_switch.clients import Screenshot
from control_switch.screens import Screen
from control_switch.types import Rect


class TemplateScreen(Screen):
    """TEMPLATES 里每一块都和截图上同一个位置够像，才是这个画面。

    模板是和画面类放在同一个文件夹里的 PNG，从 720p 的真机截图上按区域裁下来。淡入、放大出现的画面，
    动画没放完时比不上，等到的就是已经停稳、按键不会被吞的画面。
    """

    # (模板 PNG 的路径, 它在截图上的区域)
    TEMPLATES: tuple[tuple[Path, Rect], ...]
    # 每一块都要比这个像，0 到 1
    MIN_SIMILARITY = 0.93

    @staticmethod
    @cache
    def _template(path: Path) -> Screenshot:
        return Screenshot(path.read_bytes())

    def _check(self, screenshot: Screenshot) -> bool:
        return all(
            screenshot.similarity(rect, self._template(path), label=self.description)
            >= self.MIN_SIMILARITY
            for path, rect in self.TEMPLATES
        )
