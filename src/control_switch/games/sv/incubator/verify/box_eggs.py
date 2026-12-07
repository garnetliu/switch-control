from functools import cache
from importlib.resources import files

import cv2
import numpy as np

from control_switch.verify import ImageChecker

from ..config import IncubatorConfig


@cache
def _egg_template() -> np.ndarray:
    """盒子格子里蛋的模板：格子缩成 120×120 时蛋身中间的一块。"""
    path = files("control_switch.games.sv") / "data" / "box_egg.png"
    template = cv2.imread(str(path))
    if template is None:
        raise RuntimeError(f"读不到蛋的模板 {path}")
    return template


def box_eggs(image: ImageChecker, config: IncubatorConfig) -> list[tuple[int, int]]:
    """盒子里哪些格子是蛋，返回 (行, 列)：每一格缩成 120×120 和蛋的模板比，匹配度超过 0.9 的是蛋。

    光标停着的那一格里的蛋会被压扁，比不出来，调用前先把光标移到格子外面。
    """
    template = _egg_template()
    eggs = []
    for row in range(config.box_rows):
        for col in range(config.box_columns):
            # 第 0 行第 0 列的格子，相邻两格横向隔 0.0656、纵向隔 0.1167
            left, top = 0.234 + 0.0656 * col, 0.183 + 0.1167 * row
            cell = cv2.resize(
                image.crop(((left, top), (left + 0.0625, top + 0.111)), label="盒子里的蛋"),
                (120, 120),
            )
            if float(cv2.matchTemplate(cell, template, cv2.TM_CCOEFF_NORMED).max()) > 0.9:
                eggs.append((row, col))
    return eggs
