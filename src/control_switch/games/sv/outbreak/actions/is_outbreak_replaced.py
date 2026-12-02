"""看要刷的那个大量出现是不是被游戏换掉了。"""

from ..keys import OUTBREAK_KEYS
from ..session import OutbreakSession


def is_outbreak_replaced(sw: OutbreakSession) -> bool:
    """要刷的那个大量出现的种类、形态、中心，和 initialize 在标题画面改成的（config 里的）不一样了。

    游戏每天过零点会把所有大量出现换一批：种类、位置都变，击败数归零（真机上 0 点过后几分钟，
    身边的斯魔茶从每轮 9 只左右掉到 0~3 只）。要先存过档，存档块里才是游戏现在的那一份。
    config.setup 关着、或者 config.species 空着（没让改种类）时不比种类和形态；config.center 是 None 时不比中心。
    """
    config = sw.config
    if not config.setup:
        return False
    keys = OUTBREAK_KEYS[config.region][config.index]
    if config.species:
        current = (sw.blocks.read_int(keys.species), sw.blocks.read_byte(keys.form))
        if current != (sw.blocks.species_id(config.species), config.form):
            return True
    if config.center is not None:
        # 写进去的是 float，读回来和配置里的数差一点点；差 1 米以上才算换了地方
        center = sw.blocks.read_floats(keys.center, 3)
        if any(abs(now - wanted) > 1.0 for now, wanted in zip(center, config.center, strict=True)):
            return True
    return False
