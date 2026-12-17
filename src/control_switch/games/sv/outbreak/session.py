"""OutbreakSession：大量出现刷闪这个脚本的一次运行。"""

import threading
from pathlib import Path

import tomlkit

from control_switch.clients import EnvError, Pkhex, RunFileError
from control_switch.config import RUN_FILE
from control_switch.session import Session

from .config import OutbreakConfig


class OutbreakSession(Session[OutbreakConfig]):
    """大量出现刷闪这次运行的状态：做哪个三明治（main.toml）、PKHeX、每台机器吃三明治的记录。

    main.toml 里除了 script 和 team，还写做哪个三明治（见 take），
    脚本自己在 [sandwich] 里记每台机器吃三明治时的游戏时间（秒）。
    要刷的大量出现由人在开始之前走过去站好，这里不管。
    """

    # main.toml 里记三明治的表
    _SANDWICH = "sandwich"
    # 三明治的食力：除了闪耀力、称号力之外的那一种
    _SANDWICH_POWERS = ("遭遇力", "大大力", "小小力")
    # 宝可梦的 18 种属性
    _TYPES = (
        "一般", "格斗", "飞行", "毒", "地面", "岩石", "虫", "幽灵", "钢",
        "火", "水", "草", "电", "超能力", "冰", "龙", "恶", "妖精",
    )  # fmt: skip

    def __init__(self, *, directory: Path):
        super().__init__(directory=directory)
        if self.config.pkhex_api_url is None:
            raise EnvError(
                ".env 里要写 PKHEX_API_URL（PKHeX 服务的地址），例如 http://127.0.0.1:8787"
            )
        self.pkhex = Pkhex(self.config.pkhex_api_url)
        # 几台机器的线程都会改 main.toml 里的 [sandwich]
        self._run_file_lock = threading.Lock()

    def _create_config(self) -> OutbreakConfig:
        return OutbreakConfig()

    @classmethod
    def take(cls, directory: Path, script: str) -> None:
        super().take(directory, script)
        with (directory / RUN_FILE).open("a", encoding="utf-8") as file:
            file.write(
                "# 做哪个三明治：食力写遭遇力、大大力、小小力里的一种，属性写宝可梦的属性（和刷的宝可梦一样）\n"
                'sandwich_power = "小小力"\n'
                'sandwich_type = "草"\n'
            )

    def _load_settings(self) -> None:
        super()._load_settings()
        settings = self._read_run_file()
        path = self.directory / RUN_FILE
        power = settings.get("sandwich_power")
        if power not in self._SANDWICH_POWERS:
            raise RunFileError(
                f"{path} 的 sandwich_power 写的是 {power!r}，只能是 {'、'.join(self._SANDWICH_POWERS)}"
            )
        kind = settings.get("sandwich_type")
        if kind not in self._TYPES:
            raise RunFileError(
                f"{path} 的 sandwich_type 写的是 {kind!r}，只能是 {'、'.join(self._TYPES)}"
            )
        self.sandwich_power: str = power
        self.sandwich_type: str = kind

    def sandwich_eaten_at(self, switch: str) -> int | None:
        """这台机器上次吃三明治时的游戏时间（秒）；没有记录返回 None。"""
        with self._run_file_lock:
            eaten = self._read_run_file().get(self._SANDWICH, {}).get(switch)
        return eaten if isinstance(eaten, int) and not isinstance(eaten, bool) else None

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
