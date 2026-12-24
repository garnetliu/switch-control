"""一次运行的状态：配置、main.toml 里的设置、叫停的信号。"""

import logging
import threading
import time
import tomllib
from abc import ABC, abstractmethod
from collections.abc import Mapping
from datetime import datetime
from pathlib import Path
from typing import Any

import tomlkit

from control_switch.clients import (
    CancelledError,
    Discord,
    Log,
    RunFileError,
    Screenshot,
)
from control_switch.config import RUN_FILE, BaseConfig


class Session[ConfigT: BaseConfig](ABC):
    """一次运行的状态：配置、这次运行的目录、main.toml 里的设置（script、team、脚本自己的项）、发通知的 Discord、叫停的信号。

    等画面在 Flow 里，每台机器的流程用自己的设备等。
    怎么运行（开线程、开关设备、出错叫停）由 games 里的 Script 管，这里不管。
    每个脚本有自己的 Session：继承 Session[自己的配置类]，写上 _create_config()；main.toml 有自己的项时覆盖 take、_load_settings。
    """

    def __init__(self, *, directory: Path):
        """self.config 由 _create_config 建。directory 是这次运行的目录 runs/<脚本>/<名字>/，读它的 main.toml。"""
        self._config = self._create_config()
        self.directory = directory
        # 几台机器的线程都会改 main.toml 里的记录
        self._run_file_lock = threading.Lock()
        self._load_settings()
        # 发通知的 Discord 频道，.env 里没写 DISCORD_WEBHOOK_URL 就不发
        self.discord = Discord(self._config.discord_webhook_url)
        # 叫停所有机器的信号：设备的每次调用、等画面时的每次停顿都看它
        self.cancelled = threading.Event()
        self._cancel_lock = threading.Lock()
        self.log = Log(directory)

    @property
    def config(self) -> ConfigT:
        """这个脚本的配置。只读，所以子类的 Session 可以当成父类用（比如交给只认 Session[BaseConfig] 的流程）。"""
        return self._config

    @classmethod
    def take(cls, directory: Path, script: str) -> None:
        """建一次运行：建 directory，写 main.toml，script 是脚本名，team 留空，用的人自己填。

        脚本在 main.toml 里有自己多出来的设置时覆盖它。
        """
        directory.mkdir(parents=True)
        (directory / RUN_FILE).write_text(
            f'script = "{script}"\n'
            '# 用哪几台机器，写 switches.toml 里 [switch.名字] 的名字，例如 ["lite", "living"]\n'
            "team = []\n",
            encoding="utf-8",
        )

    @abstractmethod
    def _create_config(self) -> ConfigT:
        """建这个脚本的配置。"""

    def _read_run_file(self) -> dict[str, Any]:
        """把 directory 里的 main.toml 读成一张表。没有这个文件、格式不对抛 RunFileError。"""
        path = self.directory / RUN_FILE
        if not path.exists():
            raise RunFileError(f"没有 {path}，先建这次运行")
        try:
            return tomllib.loads(path.read_text(encoding="utf-8"))
        except tomllib.TOMLDecodeError as error:
            raise RunFileError(f"{path} 格式不对：{error}") from None

    def _load_settings(self) -> None:
        """从 main.toml 读出来的表里取 script 和 team 并检查，写错了抛 RunFileError（path 用在报错里）。

        每个游戏、每个脚本的 Session 覆盖它：先调父类，再取自己多出来的项。
        """
        settings = self._read_run_file()
        path = self.directory / RUN_FILE
        script = settings.get("script")
        if not isinstance(script, str) or not script:
            raise RunFileError(f'{path} 里要写 script（脚本名），例如 script = "swsh/max-lair"')
        team = settings.get("team")
        example = 'team = ["living"]'
        if not isinstance(team, list) or not all(isinstance(name, str) for name in team):
            raise RunFileError(
                f"{path} 的 team 要写成机器名的数组，例如 {example}，现在是 {team!r}"
            )
        if not team:
            raise RunFileError(f"{path} 的 team 是空的，至少写一台机器，例如 {example}")
        if len(set(team)) != len(team):
            raise RunFileError(f"{path} 的 team 里有重复的机器名：{team}，每台只能写一次")
        self.script = script
        self.team = tuple(team)

    def _read_records(self, table: str) -> dict[str, Any]:
        """main.toml 的 [table] 里的记录：名字 → 值。没有这张表是空的，写的不是表抛 RunFileError。"""
        with self._run_file_lock:
            records = self._read_run_file().get(table, {})
        if not isinstance(records, dict):
            raise RunFileError(
                f"{self.directory / RUN_FILE} 的 {table} 要写成 [{table}] 这样的表，现在是 {records!r}"
            )
        return records

    def _write_record(self, table: str, key: str, value: Any) -> None:
        """在 main.toml 的 [table] 里把 key 记成 value，没有这张表就建。每台机器各记一份的，key 写机器名。"""
        self._update_table(table, {key: value})

    def _clear_record(self, table: str, key: str) -> None:
        """删掉 main.toml 的 [table] 里 key 这一项，没有就什么都不做。"""
        self._update_table(table, {key: None})

    def _update_table(self, table: str, values: Mapping[str, Any]) -> None:
        """在 main.toml 的 [table] 里改 values 里的项，值是 None 的删掉，其余的项和注释不动。

        没有这张表就建；表里套着的表用点隔开，例如 machines.living。
        """
        path = self.directory / RUN_FILE
        with self._run_file_lock:
            document = tomlkit.parse(path.read_text(encoding="utf-8"))
            records: Any = document
            *parents, last = table.split(".")
            for name in parents:
                if name not in records:
                    records[name] = tomlkit.table(is_super_table=True)
                records = records[name]
            if last not in records:
                records[last] = tomlkit.table()
            records = records[last]
            for key, value in values.items():
                if value is None:
                    records.pop(key, None)
                else:
                    records[key] = value
            path.write_text(tomlkit.dumps(document), encoding="utf-8")

    def _delete_table(self, table: str) -> None:
        """删掉 main.toml 的 [table]，没有就什么都不做。"""
        path = self.directory / RUN_FILE
        with self._run_file_lock:
            document = tomlkit.parse(path.read_text(encoding="utf-8"))
            if table in document:
                del document[table]
                path.write_text(tomlkit.dumps(document), encoding="utf-8")

    def cancel(self, reason: str) -> None:
        """叫停所有机器：每台在下一次调用设备、或者等画面的停顿里抛 CancelledError。几条线程同时调只记第一个原因。"""
        with self._cancel_lock:
            if self.cancelled.is_set():
                return
            self.cancelled.set()
        logging.warning(f"叫停所有机器：{reason}")

    def pause(self, seconds: float) -> None:
        """停 seconds 秒（等画面时两次截图之间、流程里要等一段固定时间时）；停的时候被叫停就马上抛 CancelledError。"""
        if self.cancelled.wait(seconds):
            raise CancelledError

    def save_screenshots(
        self, switch: str, kind: str, label: str, screenshots: list[Screenshot]
    ) -> Path:
        """把一组截图按顺序存进这次运行的目录下的 <机器名>/<kind>/<时间>-<label>/，返回这个文件夹。

        最后一张画上检查过的区域，其余存原图：框和说明会盖住检查的地方，存原图才能拿来重新算。
        label 里的 / 换成全角的 ／，不然会被当成多一层目录。
        """
        label = label.replace("/", "／")
        folder = self.directory / switch / kind / f"{time.strftime('%Y%m%d-%H%M%S')}-{label}"
        for index, screenshot in enumerate(screenshots, start=1):
            taken = datetime.fromtimestamp(screenshot.time)
            path = folder / f"{index:03d}-{taken:%H%M%S-%f}.jpg"
            if index == len(screenshots):
                screenshot.save_with_marks(path)
            else:
                screenshot.save(path)
        return folder
