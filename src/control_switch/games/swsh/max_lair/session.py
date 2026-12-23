"""MaxLairSession：极巨大冒险这次运行的状态。"""

from pathlib import Path
from typing import Any

from control_switch.clients import RunFileError
from control_switch.config import RUN_FILE
from control_switch.session import Session

from .clients import SharedData
from .config import MaxLairConfig
from .types import Items, KeepPath, Record, Round, Shiny


class MaxLairSession(Session[MaxLairConfig]):
    """极巨大冒险这次运行的状态：所有机器共用的数据 shared。

    main.toml 里 team 的第一台是房主。下次启动还要用的数据脚本自己记在它的
    [round]、[keep_path]、[record]、[items] 里，启动时读进 shared；[items] 用的人也可以自己填。
    """

    def __init__(self, *, directory: Path):
        super().__init__(directory=directory)
        self.shared = self._load_shared()

    @classmethod
    def take(cls, directory: Path, script: str) -> None:
        super().take(directory, script)
        with (directory / RUN_FILE).open("a", encoding="utf-8") as file:
            file.write(
                "\n"
                "# 每台机器现在有多少极矿石和球，可以不填；脚本在游戏里读到了，会改成读到的数量\n"
                "# 一台机器写一段，把 xxxx 换成上面 team 里的机器名，例如 [items.living]；有几台就复制几段\n"
                "[items.xxxx]\n"
                '# 极矿石的数量，例如 ore = 12，不知道就留着 ""\n'
                'ore = ""\n'
                '# 每种球的数量，例如 { "究极球" = 30 }，不知道就留着 ""；有别的球用逗号隔开接着写\n'
                'balls = { "究极球" = "" }\n'
            )

    def _create_config(self) -> MaxLairConfig:
        return MaxLairConfig()

    def _load_shared(self) -> SharedData:
        """用 main.toml 里记着的建 SharedData，没记过的是空的。缺了要写的项、有不认识的项抛 RunFileError。"""
        round_, keep_path, record = (
            self._read_table(table) for table in ("round", "keep_path", "record")
        )
        try:
            if "shinies" in record:
                record["shinies"] = tuple(Shiny(**shiny) for shiny in record["shinies"])
            return SharedData(
                len(self.team),
                self.cancelled,
                unfinished_round=Round(**round_) if round_ else None,
                keep_path=KeepPath(**keep_path) if keep_path else None,
                record=Record(**record) if record else None,
                items=self._load_items(),
            )
        except TypeError as error:
            raise RunFileError(f"{self.directory / RUN_FILE} 格式不对：{error}") from None

    def _load_items(self) -> dict[str, Items]:
        """main.toml 的 [items]：机器名 → 极矿石和球，空着的当成不知道。写错了抛 RunFileError。"""
        items: dict[str, Items] = {}
        for machine, item in self._read_records("items").items():
            where = f"items.{machine}"
            if not isinstance(item, dict) or not item.keys() <= {"ore", "balls"}:
                raise RunFileError(
                    f"{self.directory / RUN_FILE} 的 [{where}] 里只能写 ore 和 balls，现在是 {item!r}"
                )
            balls = item.get("balls", {})
            if not isinstance(balls, dict):
                raise RunFileError(
                    f'{self.directory / RUN_FILE} 的 {where}.balls 要写成 {{ "究极球" = 10 }} 这样，'
                    f"现在是 {balls!r}"
                )
            counts = {
                ball: self._read_count(f"{where}.balls.{ball}", count)
                for ball, count in balls.items()
            }
            items[machine] = Items(
                ore=self._read_count(f"{where}.ore", item.get("ore", "")),
                balls={ball: count for ball, count in counts.items() if count is not None},
            )
        return items

    def _read_count(self, where: str, value: Any) -> int | None:
        """用的人填的数量，带不带引号都行，空着是 None。不是数字抛 RunFileError，where 是它在 main.toml 里的位置。"""
        text = str(value).strip()
        if not text:
            return None
        if not text.isdecimal():
            raise RunFileError(
                f"{self.directory / RUN_FILE} 的 {where} 要写数字，不知道就空着，现在是 {value!r}"
            )
        return int(text)

    def _read_table(self, table: str) -> dict[str, Any]:
        """main.toml 的 [table]，数组换成元组。"""
        return {
            key: tuple(value) if isinstance(value, list) else value
            for key, value in self._read_records(table).items()
        }
