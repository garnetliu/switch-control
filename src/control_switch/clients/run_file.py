"""RunFile：一次运行的 main.toml。"""

import threading
import tomllib
from collections.abc import Collection, Iterable, Mapping
from pathlib import Path
from typing import Any, ClassVar

import tomlkit

from control_switch.config import RUN_FILE

from .errors import RunFileError


class RunFile:
    """一次运行的 main.toml：用的人填的设置，和脚本自己记的、下次启动还要用的数据。

    每个脚本都有 script 和 team。有自己的项的脚本继承它：SETTINGS 写新建时多出来的内容，_load 里读自己的项。
    写错了都抛 RunFileError。
    """

    # 新建 main.toml 时接在 script 和 team 后面的内容
    SETTINGS: ClassVar[str] = ""

    def __init__(self, directory: Path):
        """directory 是这次运行的目录，读它的 main.toml。"""
        self.path = directory / RUN_FILE
        # 几台机器的线程都会改
        self._lock = threading.Lock()
        self._load(self._read())

    @classmethod
    def take(cls, directory: Path, script: str) -> None:
        """建一次运行：建 directory，写 main.toml，script 是脚本名，team 留空，用的人自己填。"""
        directory.mkdir(parents=True)
        (directory / RUN_FILE).write_text(
            f'script = "{script}"\n'
            '# 用哪几台机器，写 switches.toml 里 [switch.名字] 的名字，例如 ["lite", "living"]\n'
            f"team = []\n{cls.SETTINGS}",
            encoding="utf-8",
        )

    def _load(self, settings: Mapping[str, Any]) -> None:
        """从整个文件的内容 settings 里取出每一项，检查过后记在自己身上。子类覆盖它：先调父类，再取自己的项。"""
        script = settings.get("script")
        if not isinstance(script, str) or not script:
            raise RunFileError(
                f'{self.path} 里要写 script（脚本名），例如 script = "swsh/max-lair"'
            )
        team = settings.get("team")
        example = 'team = ["living"]'
        if not isinstance(team, list) or not all(isinstance(name, str) for name in team):
            raise RunFileError(
                f"{self.path} 的 team 要写成机器名的数组，例如 {example}，现在是 {team!r}"
            )
        if not team:
            raise RunFileError(f"{self.path} 的 team 是空的，至少写一台机器，例如 {example}")
        if len(set(team)) != len(team):
            raise RunFileError(f"{self.path} 的 team 里有重复的机器名：{team}，每台只能写一次")
        self.script = script
        self.team = tuple(team)

    # 检查一项：key 是这一项的名字，写在报错里

    def _text(self, key: str, value: Any) -> str:
        """value 要是字符串。"""
        if not isinstance(value, str):
            raise RunFileError(
                f'{self.path} 的 {key} 写的是 {value!r}，要写字符串，不管就写空的 ""'
            )
        return value

    def _choice[T](self, key: str, value: Any, choices: Collection[T]) -> T:
        """value 要是 choices 里的一个。"""
        for choice in choices:
            if choice == value:
                return choice
        raise RunFileError(
            f"{self.path} 的 {key} 写的是 {value!r}，只能是 {'、'.join(map(str, choices))}"
        )

    def _count(self, key: str, value: Any) -> int:
        """value 要是数量，带不带引号都行。"""
        text = str(value).strip()
        if not text.isdecimal():
            raise RunFileError(f"{self.path} 的 {key} 要写数字，现在是 {value!r}")
        return int(text)

    # 读写文件

    def _read(self) -> dict[str, Any]:
        """整个文件的内容。没有这个文件、格式不对抛 RunFileError。"""
        if not self.path.exists():
            raise RunFileError(f"没有 {self.path}，先建这次运行")
        try:
            return tomllib.loads(self.path.read_text(encoding="utf-8"))
        except tomllib.TOMLDecodeError as error:
            raise RunFileError(f"{self.path} 格式不对：{error}") from None

    def _table(self, settings: Mapping[str, Any], table: str) -> dict[str, Any]:
        """settings 里的 [table]，数组换成元组。没有这张表是空的，写的不是表抛 RunFileError。"""
        records = settings.get(table, {})
        if not isinstance(records, dict):
            raise RunFileError(
                f"{self.path} 的 {table} 要写成 [{table}] 这样的表，现在是 {records!r}"
            )
        return {key: self._to_tuple(value) for key, value in records.items()}

    def _update_table(self, table: str, values: Mapping[str, Any]) -> None:
        """在 [table] 里改 values 里的项，值是 None、空的元组的删掉，其余的项和注释不动。

        没有这张表就建；表里套着的表用点隔开，例如 machines.living。
        """
        with self._lock:
            document = tomlkit.parse(self.path.read_text(encoding="utf-8"))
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
                if value is None or value == ():
                    records.pop(key, None)
                else:
                    records[key] = value
            self.path.write_text(tomlkit.dumps(document), encoding="utf-8")

    def _replace_tables(self, table: str, rows: Iterable[Mapping[str, Any]]) -> None:
        """把全部 [[table]] 换成 rows，每一项一段；rows 是空的就都删掉。"""
        with self._lock:
            document = tomlkit.parse(self.path.read_text(encoding="utf-8"))
            document.pop(table, None)
            tables = tomlkit.aot()
            for row in rows:
                tables.append(tomlkit.item(dict(row)))
            if tables:
                document[table] = tables
            self.path.write_text(tomlkit.dumps(document), encoding="utf-8")

    def _delete_table(self, table: str) -> None:
        """删掉 [table]，没有就什么都不做。"""
        with self._lock:
            document = tomlkit.parse(self.path.read_text(encoding="utf-8"))
            if table in document:
                del document[table]
                self.path.write_text(tomlkit.dumps(document), encoding="utf-8")

    @classmethod
    def _to_tuple(cls, value: Any) -> Any:
        """数组换成元组，里面的数组也换。"""
        return tuple(cls._to_tuple(item) for item in value) if isinstance(value, list) else value
