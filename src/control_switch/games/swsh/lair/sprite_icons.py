"""战斗画面上的宝可梦小图标：从上游的精灵大图切出来，放大到屏幕上的大小，和截图上的图标比。

小图来自 data/pokemon_sprites/（来源见那里的 README.md）。720 行的画面上，图标比上游小图大：
- 队友的图标（战斗画面左上角，宝可梦列表上我方的卡片）是 4/3 倍，白底；
- 宝可梦列表上对手卡片的图标是 8/3 倍（两倍的队友图标），整只染成红色，右下角压着性别标记，所以只比明暗。
倍数是拿真机样本量出来的（队友 garbodor 在 1.30～1.36 倍之间匹配度最高，对手在 2.6～2.7 倍之间）。
"""

import json
from collections.abc import Iterable
from pathlib import Path

import cv2
import numpy as np

# 720 行的画面上队友图标是上游小图的几倍，对手图标是几倍；别的大小的画面由 GameData 再乘比例
ALLY_SCALE = 4 / 3
OPPONENT_SCALE = 8 / 3
# 切出的小图四周补的白边（上游小图的像素数）：图标在取景框里的位置有偏差时，也能整个放进去比
MARGIN = 20


def load_icons(
    directory: Path, name_ids: Iterable[str], scale: float, gray: bool
) -> dict[str, np.ndarray]:
    """{name_id: 白底的图标}，放大 scale 倍，四周补白边；gray 是 True 时转成灰度。

    directory 是 data/pokemon_sprites/；name_id 和上游 slug 不一样的按 slug_aliases.json 换。
    """
    meta = json.loads((directory / "PokemonSprites.json").read_text(encoding="utf-8"))
    aliases: dict[str, str] = json.loads((directory / "slug_aliases.json").read_text("utf-8"))
    sheet = cv2.imread(str(directory / "PokemonSprites.png"), cv2.IMREAD_UNCHANGED)
    if sheet is None:
        raise FileNotFoundError(f"读不出精灵大图：{directory / 'PokemonSprites.png'}")
    height, width = meta["spriteHeight"], meta["spriteWidth"]
    locations = meta["spriteLocations"]
    icons = {}
    for name_id in name_ids:
        location = locations[aliases.get(name_id, name_id)]
        top, left = location["top"], location["left"]
        cell = sheet[top : top + height, left : left + width]
        alpha = cell[:, :, 3:4] / 255.0
        white = (cell[:, :, :3] * alpha + 255 * (1 - alpha)).astype(np.uint8)
        padded = cv2.copyMakeBorder(
            white, MARGIN, MARGIN, MARGIN, MARGIN, cv2.BORDER_CONSTANT, value=(255, 255, 255)
        )
        icon = cv2.resize(padded, None, fx=scale, fy=scale, interpolation=cv2.INTER_LINEAR)
        icons[name_id] = cv2.cvtColor(icon, cv2.COLOR_BGR2GRAY) if gray else icon
    return icons


def match_score(icon: np.ndarray, area: np.ndarray) -> float:
    """截图上取下的 area 在图标 icon 里的最高匹配度（归一化相关系数，最高 1）。

    icon 上几乎一片平的窗口（全是白底）不算：这样的窗口会算出虚高的分。
    """
    min_std = 8.0
    result = cv2.matchTemplate(icon, area, cv2.TM_CCOEFF_NORMED)
    height, width = area.shape[:2]
    gray = (
        icon.astype(np.float32)
        if icon.ndim == 2
        else cv2.cvtColor(icon, cv2.COLOR_BGR2GRAY).astype(np.float32)
    )
    mean = cv2.boxFilter(gray, -1, (width, height), borderType=cv2.BORDER_CONSTANT)
    squares = cv2.boxFilter(gray * gray, -1, (width, height), borderType=cv2.BORDER_CONSTANT)
    std = np.sqrt(np.maximum(squares - mean * mean, 0))
    top, left = height // 2, width // 2
    std = std[top : top + result.shape[0], left : left + result.shape[1]]
    return float(np.where(std >= min_std, result, 0).max())
