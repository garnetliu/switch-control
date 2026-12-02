"""开始前检查 config 里用户填的值。"""

from ..balls import BALL_NAMES
from ..keys import OUTBREAK_KEYS
from ..session import OutbreakSession


def check_config(sw: OutbreakSession) -> None:
    """检查 config 里填的值对不对，不对马上抛 ValueError，写明是哪一项（要在存档、关游戏之前查）。

    region 要是有的地图，index 要在这张地图能有的个数里，species 要是有这个名字的宝可梦（空着不改种类），
    throw_ball 要是有的球，keep_ball 要是有的球（空着不改球）。
    """
    config = sw.config
    if config.region not in OUTBREAK_KEYS:
        raise ValueError(
            f"config.region 写的「{config.region}」不对，只能是 {'、'.join(OUTBREAK_KEYS)}"
        )
    count = len(OUTBREAK_KEYS[config.region])
    if not 0 <= config.index < count:
        raise ValueError(
            f"config.index 写的 {config.index} 不对，{config.region}的大量出现是 0 到 {count - 1}"
        )
    if config.species:
        try:
            sw.blocks.species_id(config.species)
        except ValueError as error:
            raise ValueError(f"config.species 写的「{config.species}」不对：{error}") from error
    if config.throw_ball not in BALL_NAMES:
        raise ValueError(f"config.throw_ball 写的「{config.throw_ball}」不是球的名字")
    if config.keep_ball and config.keep_ball not in BALL_NAMES:
        raise ValueError(f"config.keep_ball 写的「{config.keep_ball}」不是球的名字")
