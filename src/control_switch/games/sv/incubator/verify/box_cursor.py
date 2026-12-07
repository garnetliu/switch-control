from collections.abc import Sequence
from functools import cache
from importlib.resources import files

import cv2
import numpy as np

from control_switch.types import Rect
from control_switch.verify import ImageChecker

from ..config import IncubatorConfig
from ..types import Cursor


@cache
def _arrow_template(height: int) -> tuple[np.ndarray, np.ndarray]:
    """光标箭头的模板和掩码：1080p 截图上截下来的空心倒三角，掩码只留三角形那一圈，中间露出的背景不比。

    height 是截图的高度，不是 1080 行时模板和掩码按比例缩放（botbase 的截图是 720 行）。
    """
    path = files("control_switch.games.sv") / "data" / "box_cursor.png"
    image = cv2.imread(str(path), cv2.IMREAD_UNCHANGED)
    if image is None:
        raise RuntimeError(f"读不到光标箭头的模板 {path}")
    if height != 1080:
        scale = height / 1080
        size = (round(image.shape[1] * scale), round(image.shape[0] * scale))
        image = cv2.resize(image, size, interpolation=cv2.INTER_AREA)
    # 缩放后掩码边上会出现半透明的值，过半的才算
    mask = np.where(image[..., 3] >= 128, 255, 0).astype(np.uint8)
    return image[..., :3], cv2.merge([mask] * 3)


def box_cursor(image: ImageChecker, config: IncubatorConfig) -> Cursor | None:
    """盒子画面里光标在哪：队伍返回 ("party", 行, 0)，盒子返回 ("slots", 行, 列)，
    格子外面返回 ("other", 第几个, 0)（0 盒子名、1「一览」、2「搜寻」）。
    找不到箭头返回 None：拿起、放下、移动的动画中间箭头会消失，调用的地方当作还没认到，接着等或者接着按。

    光标是一个空心的倒三角箭头，所有能停的位置都是固定的。每个位置框住箭头上下晃动的范围，
    在框里找箭头的模板，取匹配度最高并且超过 0.8 的位置。
    """
    # 坐标都是占画面宽高的比例。每个框比箭头宽 6 像素、高 17 像素，刚好包住箭头上下晃的范围；
    # 盒子相邻两格横向隔 0.0656、纵向隔 0.1167，队伍每一行和盒子每一行一样高
    party: Sequence[Rect] = [
        ((0.1445, 0.1685 + 0.1167 * row), (0.1872, 0.2435 + 0.1167 * row))
        for row in range(config.party_rows)
    ]
    slots: Sequence[Sequence[Rect]] = [
        [
            (
                (0.2453 + 0.0656 * col, 0.1685 + 0.1167 * row),
                (0.2880 + 0.0656 * col, 0.2435 + 0.1167 * row),
            )
            for col in range(config.box_columns)
        ]
        for row in range(config.box_rows)
    ]
    # 盒子名、「一览」、「搜寻」
    others: Sequence[Rect] = [
        ((0.4086, 0.0755), (0.4513, 0.1505)),
        ((0.3015, 0.7894), (0.3442, 0.8644)),
        ((0.5148, 0.7894), (0.5575, 0.8644)),
    ]
    candidates: Sequence[tuple[Cursor, Rect]] = [
        *((("party", row, 0), rect) for row, rect in enumerate(party)),
        *(
            (("slots", row, col), rect)
            for row, cells in enumerate(slots)
            for col, rect in enumerate(cells)
        ),
        *((("other", index, 0), rect) for index, rect in enumerate(others)),
    ]
    template, mask = _arrow_template(image.bgr.shape[0])
    best: tuple[float, Cursor] | None = None
    for cursor, rect in candidates:
        area = image.crop(rect, label="盒子光标")
        if area.shape[0] < template.shape[0] or area.shape[1] < template.shape[1]:
            continue
        result = cv2.matchTemplate(area, template, cv2.TM_CCOEFF_NORMED, mask=mask)
        # 整块颜色一样的区域算出来是 nan 或 inf
        score = float(np.nan_to_num(result, nan=0.0, posinf=0.0, neginf=0.0).max())
        if score >= 0.8 and (best is None or score > best[0]):
            best = (score, cursor)
    return None if best is None else best[1]
