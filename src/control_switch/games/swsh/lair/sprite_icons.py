"""战斗画面上的宝可梦小图标：从上游的精灵大图切出来，放大到屏幕上的大小，和截图上的图标比。

小图来自 data/pokemon_sprites/（来源见那里的 README.md）。720 行的画面上，图标比上游小图大：
- 队友的图标（战斗画面左上角，宝可梦列表上我方的卡片）是 4/3 倍，白底；
- 宝可梦列表上对手卡片的图标是 8/3 倍（两倍的队友图标），整只染成红色，所以转成灰度只比明暗；
  只比图标本身的像素（上游小图不透明的地方），背景、名字的白框不算。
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
# 对手卡片上除了普通样子还会显示的样子（上游 slug）：能超极巨化的另外加 slug-gmax
# （铝钢龙、颤弦蝾螈、布莉姆温在列表上是超极巨化的样子，暴噬龟、大王铜象是普通的），基格尔德有 10% 和完全体
OTHER_FORMS = {"zygarde": ("zygarde-10", "zygarde-complete")}


def load_icons(
    directory: Path, name_ids: Iterable[str], scale: float, gray: bool, suffix: str = ""
) -> dict[str, np.ndarray]:
    """{name_id: 白底的图标}，放大 scale 倍，四周补白边；gray 是 True 时转成灰度。

    directory 是 data/pokemon_sprites/；name_id 和上游 slug 不一样的按 slug_aliases.json 换。
    suffix 是上游 slug 后面再接的一段（雌性样子不一样的是 "-f"）：给了就只切大图里有这个样子的那几只。
    """
    sprites = _Sprites(directory)
    icons = {}
    for name_id in name_ids:
        # name_id 本身就分了样子的（要按 slug_aliases 换名字的）没有另外的雌性小图
        if suffix and (name_id in sprites.aliases or name_id + suffix not in sprites.locations):
            continue
        cell = sprites.cell(sprites.aliases.get(name_id, name_id) + suffix)
        alpha = cell[:, :, 3:4] / 255.0
        white = (cell[:, :, :3] * alpha + 255 * (1 - alpha)).astype(np.uint8)
        padded = cv2.copyMakeBorder(
            white, MARGIN, MARGIN, MARGIN, MARGIN, cv2.BORDER_CONSTANT, value=(255, 255, 255)
        )
        icon = cv2.resize(padded, None, fx=scale, fy=scale, interpolation=cv2.INTER_LINEAR)
        icons[name_id] = cv2.cvtColor(icon, cv2.COLOR_BGR2GRAY) if gray else icon
    return icons


def load_opponent_icons(
    directory: Path, name_ids: Iterable[str], scale: float
) -> dict[str, list[tuple[np.ndarray, np.ndarray]]]:
    """{name_id: [(灰度图标, 遮罩), ...]}：上游小图整格放大 scale 倍，不补白边；遮罩是图标本身的像素（不透明的地方）。

    一只有几种样子的每种一张：普通样子，有超极巨化样子的加上 -gmax，OTHER_FORMS 里的加上那几种。
    放大用最近邻，小图是像素画，插值会把轮廓磨糊。
    """
    sprites = _Sprites(directory)
    icons: dict[str, list[tuple[np.ndarray, np.ndarray]]] = {}
    for name_id in name_ids:
        slug = sprites.aliases.get(name_id, name_id)
        forms = [slug, f"{slug}-gmax", *OTHER_FORMS.get(slug, ())]
        icons[name_id] = []
        for form in forms:
            if form not in sprites.locations:
                continue
            cell = cv2.resize(
                sprites.cell(form), None, fx=scale, fy=scale, interpolation=cv2.INTER_NEAREST
            )
            gray = cv2.cvtColor(cell[:, :, :3], cv2.COLOR_BGR2GRAY)
            mask = np.where(cell[:, :, 3] > 128, 255, 0).astype(np.uint8)
            icons[name_id].append((gray, mask))
    return icons


def match_masked(icon: np.ndarray, mask: np.ndarray, area: np.ndarray) -> float:
    """图标在 area 里滑动，只比 mask 里的像素，返回最高的匹配度（归一化相关系数，最高 1）。

    area 要比图标大，大出来的部分就是允许图标偏移的范围。整块颜色一样时算出来是 nan 或 inf，当 0。
    """
    result = cv2.matchTemplate(area, icon, cv2.TM_CCOEFF_NORMED, mask=mask)
    return float(np.nan_to_num(result, nan=0.0, posinf=0.0, neginf=0.0).max())


class _Sprites:
    """上游的精灵大图：按 slug 切出一格（带透明度的 BGRA）。"""

    def __init__(self, directory: Path):
        meta = json.loads((directory / "PokemonSprites.json").read_text(encoding="utf-8"))
        # name_id 和上游 slug 不一样的：{name_id: slug}
        self.aliases: dict[str, str] = json.loads(
            (directory / "slug_aliases.json").read_text("utf-8")
        )
        sheet = cv2.imread(str(directory / "PokemonSprites.png"), cv2.IMREAD_UNCHANGED)
        if sheet is None:
            raise FileNotFoundError(f"读不出精灵大图：{directory / 'PokemonSprites.png'}")
        self._sheet = sheet
        self._height, self._width = meta["spriteHeight"], meta["spriteWidth"]
        # 每个 slug 在大图里的位置
        self.locations: dict[str, dict[str, int]] = meta["spriteLocations"]

    def cell(self, slug: str) -> np.ndarray:
        location = self.locations[slug]
        top, left = location["top"], location["left"]
        return self._sheet[top : top + self._height, left : left + self._width]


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
