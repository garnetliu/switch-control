"""IncubatorSession：孵蛋刷闪这次运行的状态。"""

from pathlib import Path
from typing import Any

from control_switch.clients import Discord, EnvError, RunFileError
from control_switch.config import RUN_FILE
from control_switch.session import Session

from .config import IncubatorConfig
from .types import Judgement


class IncubatorSession(Session[IncubatorConfig]):
    """孵蛋刷闪这次运行的状态：main.toml 里写的要孵的个体、性格、特性（见 take），孵出闪光时发通知的 Discord。
    每台机器孵到哪里了记在各自的 IncubatorSwitch 上。
    """

    def __init__(self, *, directory: Path):
        super().__init__(directory=directory)
        if self.config.discord_webhook_url is None:
            raise EnvError(".env 里要写 DISCORD_WEBHOOK_URL（孵出闪光时发通知的 Discord 频道）")
        self.discord = Discord(self.config.discord_webhook_url)

    def _create_config(self) -> IncubatorConfig:
        return IncubatorConfig()

    @classmethod
    def take(cls, directory: Path, script: str) -> None:
        super().take(directory, script)
        all_best = ", ".join([f'"{Judgement.BEST}"'] * 6)
        with (directory / RUN_FILE).open("a", encoding="utf-8") as file:
            file.write(
                "# 要孵的个体：评定页上六项要的判定词，顺序是 HP、攻击、防御、特攻、特防、速度。\n"
                f"# 判定词只能是：{'、'.join(Judgement)}\n"
                f"iv_target = [{all_best}]\n"
                "# 要孵的性格，评定页「性格」那一格的字；空的是不管性格\n"
                'nature_target = ""\n'
                "# 要孵的特性，能力页「特性」那一格的字；空的是不管特性。设置了的话换亲代时特性最优先\n"
                'ability_target = ""\n'
            )

    def _load_settings(self) -> None:
        super()._load_settings()
        settings = self._read_run_file()
        path = self.directory / RUN_FILE
        iv_target = settings.get("iv_target")
        if (
            not isinstance(iv_target, list)
            or len(iv_target) != 6
            or any(word not in Judgement for word in iv_target)
        ):
            raise RunFileError(
                f"{path} 的 iv_target 写的是 {iv_target!r}，要写 6 个判定词，"
                f"只能是 {'、'.join(Judgement)}"
            )
        self.iv_target: tuple[Judgement, ...] = tuple(Judgement(word) for word in iv_target)
        self.nature_target = self._text(settings, "nature_target", path)
        self.ability_target = self._text(settings, "ability_target", path)
        # 特性、个体、性格全和目标一样时 Mon.matched 的值（见 types.Mon），亲代到了这个值就不用再换
        not_best = sum(word != Judgement.BEST for word in self.iv_target)
        self.full_match = (int(bool(self.ability_target)), not_best, 1, 6 - not_best)

    @staticmethod
    def _text(settings: dict[str, Any], key: str, path: Path) -> str:
        value = settings.get(key)
        if not isinstance(value, str):
            raise RunFileError(f'{path} 的 {key} 写的是 {value!r}，要写字符串，不管就写空的 ""')
        return value
