"""读存档里的一个大量出现。"""

from ..keys import OUTBREAK_ACTIVE, OUTBREAK_KEYS
from ..session import OutbreakSession
from ..types import Outbreak


def read_outbreak(sw: OutbreakSession, region: str, index: int) -> Outbreak:
    """读 region 这张地图的第 index 个（从 0 数）大量出现。

    没有这张地图、这张地图现在没有这么多个（index 是负数也算）抛 ValueError。
    """
    if region not in OUTBREAK_ACTIVE:
        raise ValueError(f"没有「{region}」这张地图，只有 {'、'.join(OUTBREAK_ACTIVE)}")
    active = sw.blocks.read_byte(OUTBREAK_ACTIVE[region])
    if not 0 <= index < active:
        raise ValueError(f"{region}现在只有 {active} 个大量出现，没有第 {index + 1} 个")
    keys = OUTBREAK_KEYS[region][index]
    x, y, z = sw.blocks.read_floats(keys.center, 3)
    return Outbreak(
        region,
        index,
        sw.blocks.species_name(sw.blocks.read_int(keys.species)),
        sw.blocks.read_byte(keys.form),
        sw.blocks.read_bool(keys.found),
        sw.blocks.read_int(keys.knockouts),
        sw.blocks.read_int(keys.total),
        (x, y, z),
    )
