"""OpponentList：战斗菜单上按 Y 打开的宝可梦列表。"""

from collections.abc import Iterable

from control_switch.types import Rect

from ..clients import PokemonData
from .target_menu import TargetMenu


class OpponentList(TargetMenu):
    """上面一张对手的卡片，下面一排自己和队友的四张，和选招式的对象是一样的排法。"""

    description = "宝可梦列表"
    # 打开时有动画
    stable_count = 3
    # 对手卡片上的图标，四周留了挪动的位置
    OPPONENT_ICON: Rect = ((448 / 1280, 172 / 720), (645 / 1280, 337 / 720))

    def opponent(self, name_ids: Iterable[str], data: PokemonData) -> str:
        """对手的图标最像 name_ids 里的哪一只，返回 name_id。图标整个是红色的，转成灰度比。"""
        scores = {
            name_id: max(
                self.screenshot.similarity(
                    self.OPPONENT_ICON, icon, label="对手的图标", gray=True
                )
                for icon in data.opponent_icons[name_id]
            )
            for name_id in name_ids
        }
        return max(scores, key=lambda name_id: scores[name_id])
