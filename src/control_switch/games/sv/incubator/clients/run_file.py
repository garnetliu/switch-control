"""IncubatorRunFile：孵蛋刷闪的 main.toml。"""

from collections.abc import Mapping
from typing import Any, ClassVar

from control_switch.clients import RunFile, RunFileError

from ..types import Judgement


class IncubatorRunFile(RunFile):
    """孵蛋刷闪的 main.toml：要孵的个体、性格、特性。"""

    SETTINGS: ClassVar[str] = (
        "# 要孵的个体：评定页上六项要的判定词，顺序是 HP、攻击、防御、特攻、特防、速度。\n"
        f"# 判定词只能是：{'、'.join(Judgement)}\n"
        f"iv_target = [{', '.join([f'"{Judgement.BEST}"'] * 6)}]\n"
        "# 要孵的性格，评定页「性格」那一格的字；空的是不管性格\n"
        'nature_target = ""\n'
        "# 要孵的特性，能力页「特性」那一格的字；空的是不管特性。设置了的话换亲代时特性最优先\n"
        'ability_target = ""\n'
    )

    def _load(self, settings: Mapping[str, Any]) -> None:
        super()._load(settings)
        iv_target = settings.get("iv_target")
        if (
            not isinstance(iv_target, list)
            or len(iv_target) != 6
            or any(word not in Judgement for word in iv_target)
        ):
            raise RunFileError(
                f"{self.path} 的 iv_target 写的是 {iv_target!r}，要写 6 个判定词，"
                f"只能是 {'、'.join(Judgement)}"
            )
        self.iv_target: tuple[Judgement, ...] = tuple(Judgement(word) for word in iv_target)
        self.nature_target = self._text("nature_target", settings.get("nature_target"))
        self.ability_target = self._text("ability_target", settings.get("ability_target"))
        # 特性、个体、性格全和目标一样时 Mon.matched 的值（见 types.Mon），亲代到了这个值就不用再换
        not_best = sum(word != Judgement.BEST for word in self.iv_target)
        self.full_match = (int(bool(self.ability_target)), not_best, 1, 6 - not_best)
