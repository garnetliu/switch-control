"""OutbreakSession：大量出现刷闪这个脚本的一次运行。"""

import json
import logging
import threading
from pathlib import Path

import tomlkit

from control_switch.clients import Discord, EnvError, Pkhex, RunFileError
from control_switch.config import RUN_FILE
from control_switch.session import Session

from .config import OutbreakConfig
from .types import Region, SandwichRecipe


class OutbreakSession(Session[OutbreakConfig]):
    """大量出现刷闪这次运行的状态：刷哪张地图、做哪个三明治（main.toml）、PKHeX、Discord、每台机器吃三明治的记录。

    main.toml 里除了 script 和 team，还写刷哪张地图、做哪个三明治（见 take），
    脚本自己在 [sandwich] 里记每台机器吃三明治时的游戏时间（秒）。
    要刷的大量出现由人在开始之前走过去站好，这里不管。
    """

    # main.toml 里记三明治的表
    _SANDWICH = "sandwich"
    # 每种属性、每种食力的三明治做法：18 种属性 × 遭遇力、大大力、小小力，都带 3 级的闪耀力、称号力。
    # games/sv/data/sandwiches.json 里的三明治配方；调味料用 required_herba、other_herba 的第一个，再加 extra_condiments 的第一个
    _RECIPES = Path(__file__).parents[1] / "data" / "sandwiches.json"

    def __init__(self, *, directory: Path):
        super().__init__(directory=directory)
        if self.config.pkhex_api_url is None:
            raise EnvError(
                ".env 里要写 PKHEX_API_URL（PKHeX 服务的地址），例如 http://127.0.0.1:8787"
            )
        self.pkhex = Pkhex(self.config.pkhex_api_url)
        if self.config.discord_webhook_url is None:
            raise EnvError(".env 里要写 DISCORD_WEBHOOK_URL（刷到闪光时发通知的 Discord 频道）")
        self.discord = Discord(self.config.discord_webhook_url)
        # 几台机器的线程都会改 main.toml 里的 [sandwich]
        self._run_file_lock = threading.Lock()

    def _create_config(self) -> OutbreakConfig:
        return OutbreakConfig()

    @classmethod
    def take(cls, directory: Path, script: str) -> None:
        super().take(directory, script)
        with (directory / RUN_FILE).open("a", encoding="utf-8") as file:
            file.write(
                "# 刷哪张地图的大量出现：paldea（帕底亚）、kitakami（北上乡）、blueberry（蓝莓学园）\n"
                'region = "paldea"\n'
                "# 做哪个三明治：食力写遭遇力、大大力、小小力里的一种，属性写宝可梦的属性（和刷的宝可梦一样）\n"
                'sandwich_power = "小小力"\n'
                'sandwich_type = "草"\n'
            )

    def _load_settings(self) -> None:
        super()._load_settings()
        settings = self._read_run_file()
        path = self.directory / RUN_FILE
        regions = {region.name.lower(): region for region in Region}
        region = settings.get("region")
        if region not in regions:
            raise RunFileError(f"{path} 的 region 写的是 {region!r}，只能是 {'、'.join(regions)}")
        self.region = regions[region]
        power = settings.get("sandwich_power")
        kind = settings.get("sandwich_type")
        recipes = json.loads(self._RECIPES.read_text(encoding="utf-8"))
        powers = sorted({recipe["effects"][-1] for recipe in recipes})
        types = list(dict.fromkeys(recipe["type"] for recipe in recipes))
        if power not in powers:
            raise RunFileError(
                f"{path} 的 sandwich_power 写的是 {power!r}，只能是 {'、'.join(powers)}"
            )
        if kind not in types:
            raise RunFileError(
                f"{path} 的 sandwich_type 写的是 {kind!r}，只能是 {'、'.join(types)}"
            )
        recipe = next(r for r in recipes if r["type"] == kind and r["effects"][-1] == power)
        self.sandwich = SandwichRecipe(
            filling=recipe["filling"],
            condiments=(
                recipe["required_herba"],
                recipe["other_herba"][0],
                *recipe["extra_condiments"][:1],
            ),
        )

    def sandwich_expired(self, switch: str, play_time: int) -> bool:
        """这台机器没有吃三明治的记录，或者到游戏时间 play_time（秒）已经吃了超过 sandwich_seconds 秒。"""
        with self._run_file_lock:
            eaten = self._read_run_file().get(self._SANDWICH, {}).get(switch)
        if not isinstance(eaten, int) or isinstance(eaten, bool):
            logging.info("没有吃三明治的记录")
            return True
        passed = play_time - eaten
        minutes, seconds = divmod(passed, 60)
        logging.info(f"三明治吃了 {minutes} 分 {seconds} 秒（游戏时间）")
        return not 0 <= passed < self.config.sandwich_seconds

    def record_sandwich(self, switch: str, play_time: int) -> None:
        """记下这台机器吃三明治时的游戏时间（秒）。"""
        path = self.directory / RUN_FILE
        with self._run_file_lock:
            document = tomlkit.parse(path.read_text(encoding="utf-8"))
            if self._SANDWICH not in document:
                document[self._SANDWICH] = tomlkit.table()
            sandwich = document[self._SANDWICH]
            assert isinstance(sandwich, dict)
            sandwich[switch] = play_time
            path.write_text(tomlkit.dumps(document), encoding="utf-8")

    def clear_sandwich(self, switch: str) -> None:
        """删掉这台机器吃三明治的记录：重启游戏后三明治的效果没了。"""
        path = self.directory / RUN_FILE
        with self._run_file_lock:
            document = tomlkit.parse(path.read_text(encoding="utf-8"))
            sandwich = document.get(self._SANDWICH)
            if not isinstance(sandwich, dict) or switch not in sandwich:
                return
            del sandwich[switch]
            path.write_text(tomlkit.dumps(document), encoding="utf-8")
