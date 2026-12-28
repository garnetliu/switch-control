"""OutbreakRunFile：大量出现刷闪的 main.toml。"""

import json
import logging
from collections.abc import Mapping
from pathlib import Path
from typing import Any, ClassVar

from control_switch.clients import RunFile

from ..types import Region, SandwichRecipe


class OutbreakRunFile(RunFile):
    """大量出现刷闪的 main.toml：刷哪张地图、做哪个三明治；脚本自己在 [sandwich] 里记每台机器吃三明治时的游戏时间（秒）。"""

    SETTINGS: ClassVar[str] = (
        "# 刷哪张地图的大量出现：paldea（帕底亚）、kitakami（北上乡）、blueberry（蓝莓学园）\n"
        'region = "paldea"\n'
        "# 做哪个三明治：食力写遭遇力、大大力、小小力里的一种，属性写宝可梦的属性（和刷的宝可梦一样）\n"
        'sandwich_power = "小小力"\n'
        'sandwich_type = "草"\n'
    )

    # 记三明治的表
    _SANDWICH = "sandwich"
    # 每种属性、每种食力的三明治做法：18 种属性 × 遭遇力、大大力、小小力，都带 3 级的闪耀力、称号力。
    # games/sv/data/sandwiches.json 里的三明治配方；调味料用 required_herba、other_herba 的第一个，再加 extra_condiments 的第一个
    _RECIPES = Path(__file__).parents[2] / "data" / "sandwiches.json"

    def sandwich_expired(self, switch: str, play_time: int, seconds: int) -> bool:
        """这台机器没有吃三明治的记录，或者到游戏时间 play_time（秒）已经吃了超过 seconds 秒。"""
        eaten = self._table(self._read(), self._SANDWICH).get(switch)
        if not isinstance(eaten, int) or isinstance(eaten, bool):
            logging.info("没有吃三明治的记录")
            return True
        passed = play_time - eaten
        minutes, rest = divmod(passed, 60)
        logging.info(f"三明治吃了 {minutes} 分 {rest} 秒（游戏时间）")
        return not 0 <= passed < seconds

    def record_sandwich(self, switch: str, play_time: int) -> None:
        """记下这台机器吃三明治时的游戏时间（秒）。"""
        self._update_table(self._SANDWICH, {switch: play_time})

    def clear_sandwich(self, switch: str) -> None:
        """删掉这台机器吃三明治的记录：重启游戏后三明治的效果没了。"""
        self._update_table(self._SANDWICH, {switch: None})

    def _load(self, settings: Mapping[str, Any]) -> None:
        super()._load(settings)
        regions = {region.name.lower(): region for region in Region}
        self.region = regions[self._choice("region", settings.get("region"), regions)]
        recipes = json.loads(self._RECIPES.read_text(encoding="utf-8"))
        powers = sorted({recipe["effects"][-1] for recipe in recipes})
        power = self._choice("sandwich_power", settings.get("sandwich_power"), powers)
        types = list(dict.fromkeys(recipe["type"] for recipe in recipes))
        kind = self._choice("sandwich_type", settings.get("sandwich_type"), types)
        recipe = next(r for r in recipes if r["type"] == kind and r["effects"][-1] == power)
        self.sandwich = SandwichRecipe(
            filling=recipe["filling"],
            condiments=(
                recipe["required_herba"],
                recipe["other_herba"][0],
                *recipe["extra_condiments"][:1],
            ),
        )
