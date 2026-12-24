"""MaxLairSession：极巨大冒险这次运行的状态。"""

import time
from collections.abc import Mapping
from dataclasses import asdict, fields, replace
from pathlib import Path
from typing import Any

from control_switch.clients import RunFileError
from control_switch.config import RUN_FILE
from control_switch.session import Session

from .clients import PokemonData, SharedData
from .config import MaxLairConfig
from .types import BALLS, CONNECTIONS, Connection, MachineData, Record, Round, Route, Shiny


class MaxLairSession(Session[MaxLairConfig]):
    """极巨大冒险这次运行的状态：用什么连接、打哪只首领、所有机器共用的数据 shared。

    main.toml 里 team 的第一台是房主。下次启动还要用的数据脚本自己记在它的
    [round]、[route]、[record]、[machines] 里，启动时读进 shared；[machines] 里的有几项用的人也可以自己填。
    """

    def __init__(self, *, directory: Path):
        self.pokemon = PokemonData()
        super().__init__(directory=directory)
        self.shared = self._load_shared()

    @classmethod
    def take(cls, directory: Path, script: str) -> None:
        super().take(directory, script)
        with (directory / RUN_FILE).open("a", encoding="utf-8") as file:
            file.write(
                '# 用什么连接组队："local" 本地连接，"online" 互联网\n'
                'connection = "local"\n'
                '# 打哪只首领，写中文名，例如 "盖欧卡"，房主的研究员给选的里面没有它就打第一只；留着 "" 就是选「不指定」\n'
                'boss = ""\n'
                "\n"
                "# 每台机器自己的数据，可以不填\n"
                "# 一台机器写一段，把 xxxx 换成上面 team 里的机器名，例如 [machines.living]；有几台就复制几段\n"
                "[machines.xxxx]\n"
                "# 极矿石的数量，脚本读到了会改成读到的；小于 50 不用 keep path\n"
                "ore = 100\n"
                "# 抓 boss 用什么球，还有几个；脚本读到了会改成读到的，少于 10 个会提醒\n"
                'boss_ball = "究极球"\n'
                "boss_ball_count = 100\n"
                "# 抓普通的宝可梦用什么球，还有几个\n"
                'pokemon_ball = "究极球"\n'
                "pokemon_ball_count = 100\n"
            )

    def cancel(self, reason: str) -> None:
        """叫停所有机器，在等别的机器的也打断。"""
        super().cancel(reason)
        self.shared.all_ready.abort()

    def is_host(self, machine: str) -> bool:
        """machine 是不是房主。"""
        return machine == self.team[0]

    def clear_round(self, machine: str) -> None:
        """开始新的一局时清掉上一局的数据，SharedData 和 main.toml 一起清。每台机器都调，machine 是哪台在调。

        不清的：main.toml 里每台机器的极矿石、用什么球、球的数量。
        """
        # 这台机器上一局读到的，新的一局重新读
        self.shared.ore.clear(machine)
        self.shared.boss.clear(machine)
        # 下面的是所有机器共用的，只由房主清一次，别的机器什么都不做
        if not self.is_host(machine):
            return
        shared = self.shared
        if shared.record is None or shared.record.boss != self.boss:
            # 第一次打，或者 main.toml 里的 boss 换过了：战绩从头记，原来那只的路线图锁定了也清掉
            shared.record = Record(self.boss)
            self._update_table("record", self._to_toml(asdict(shared.record)))
            shared.route = None
        elif shared.route is not None and not shared.route.locked:
            # boss 没换，路线图没有锁定：只用一局，清掉
            shared.route = None
        # 走到这里路线图还在的，就是 boss 没换、路线图锁定了：留着，这一局接着用

        if shared.route is None:
            # 没有路线图了：main.toml 里的也删掉，每台机器按它算好的首发、换不换一起清
            self._delete_table("route")
            for name in list(shared.machines):
                self.update_machine(name, starter=None, swaps=())

        # 不管上面走了哪个分支都要换
        # 记下新的一局开始了：现在在 join 这一步，赢了 0 场，开始时间是现在
        # 脚本中途停了，下次启动时 Initialize 看它决定接着打还是重新开始
        shared.round = Round(step="join", wins=0, started=time.time())
        self._update_table("round", self._to_toml(asdict(shared.round)))

    def update_machine(self, machine: str, **changes: Any) -> None:
        """改 machine 自己的数据，changes 是 MachineData 的字段，SharedData 和 main.toml 一起改。"""
        self.shared.machines[machine] = replace(self.shared.machine(machine), **changes)
        self._update_table(f"machines.{machine}", self._to_toml(changes))

    def _create_config(self) -> MaxLairConfig:
        return MaxLairConfig()

    def _load_settings(self) -> None:
        super()._load_settings()
        settings = self._read_run_file()
        path = self.directory / RUN_FILE
        connection = settings.get("connection", "local")
        if connection not in CONNECTIONS:
            raise RunFileError(
                f'{path} 的 connection 要写 "local" 或 "online"，现在是 {connection!r}'
            )
        self.connection: Connection = connection
        boss = settings.get("boss", "")
        if not isinstance(boss, str) or (boss and self.pokemon.find_boss(boss) is None):
            names = "、".join(boss.name for boss in self.pokemon.bosses.values())
            raise RunFileError(f"{path} 的 boss 没有 {boss!r}，能写的有：{names}")
        # 打哪只首领，中文名，空的是选「不指定」
        self.boss = boss

    def _load_shared(self) -> SharedData:
        """用 main.toml 里记着的建 SharedData，没记过的是空的。缺了要写的项、有不认识的项抛 RunFileError。"""
        round_, route, record = (self._read_table(table) for table in ("round", "route", "record"))
        try:
            if "shinies" in record:
                record["shinies"] = tuple(Shiny(**shiny) for shiny in record["shinies"])
            return SharedData(
                self.team,
                self.cancelled,
                unfinished_round=Round(**round_) if round_ else None,
                # 不知道 seed 时 main.toml 里没有这一项
                route=Route(**{"seed": None, **route}) if route else None,
                record=Record(**record) if record else None,
                machines=self._load_machines(),
            )
        except TypeError as error:
            raise RunFileError(f"{self.directory / RUN_FILE} 格式不对：{error}") from None

    def _load_machines(self) -> dict[str, MachineData]:
        """main.toml 的 [machines]：机器名 → 这台机器自己的数据，没写的用默认值。写错了抛 RunFileError。"""
        machines: dict[str, MachineData] = {}
        default = MachineData()
        path = self.directory / RUN_FILE
        for machine, data in self._read_records("machines").items():
            where = f"machines.{machine}"
            known = [field.name for field in fields(MachineData)]
            if not isinstance(data, dict) or not data.keys() <= set(known):
                raise RunFileError(
                    f"{path} 的 [{where}] 里只能写 {'、'.join(known)}，现在是 {data!r}"
                )
            machines[machine] = MachineData(
                ore=self._read_count(machine, "ore", data.get("ore", default.ore)),
                boss_ball=self._read_ball(
                    machine, "boss_ball", data.get("boss_ball", default.boss_ball)
                ),
                boss_ball_count=self._read_count(
                    machine, "boss_ball_count", data.get("boss_ball_count", default.boss_ball_count)
                ),
                pokemon_ball=self._read_ball(
                    machine, "pokemon_ball", data.get("pokemon_ball", default.pokemon_ball)
                ),
                pokemon_ball_count=self._read_count(
                    machine,
                    "pokemon_ball_count",
                    data.get("pokemon_ball_count", default.pokemon_ball_count),
                ),
                starter=data.get("starter"),
                swaps=tuple(data.get("swaps", ())),
            )
        return machines

    def _read_count(self, machine: str, key: str, value: Any) -> int:
        """极矿石、球的数量，带不带引号都行。不是数字抛 RunFileError。"""
        text = str(value).strip()
        if not text.isdecimal():
            raise RunFileError(
                f"{self.directory / RUN_FILE} 的 machines.{machine}.{key} 要写数字，"
                f"现在是 {value!r}"
            )
        return int(text)

    def _read_ball(self, machine: str, key: str, value: Any) -> str:
        """用的人填的球名。剑盾里没有这种球抛 RunFileError。"""
        if value not in BALLS:
            raise RunFileError(
                f"{self.directory / RUN_FILE} 的 machines.{machine}.{key} 没有 {value!r}，"
                f"能写的有：{'、'.join(BALLS)}"
            )
        return value

    def _read_table(self, table: str) -> dict[str, Any]:
        """main.toml 的 [table]，数组换成元组。"""
        return {key: self._to_tuple(value) for key, value in self._read_records(table).items()}

    @classmethod
    def _to_tuple(cls, value: Any) -> Any:
        """数组换成元组，里面的数组也换。"""
        return tuple(cls._to_tuple(item) for item in value) if isinstance(value, list) else value

    @classmethod
    def _to_toml(cls, values: Mapping[str, Any]) -> dict[str, Any]:
        """写进 main.toml 的一张表。没有的（None、空的元组）写成 None，_update_table 会删掉这一项。"""
        return {key: None if value == () else value for key, value in values.items()}
