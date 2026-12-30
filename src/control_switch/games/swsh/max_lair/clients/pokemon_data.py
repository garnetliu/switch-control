"""PokemonData：极巨大冒险里的宝可梦和路线图，从 games/swsh/data 的数据文件里读，走过的新位置写回事件表。"""

import json
import logging
from collections.abc import Iterable, Mapping, Sequence
from functools import cached_property
from pathlib import Path
from typing import Any, ClassVar

import cv2
import numpy as np

from control_switch.clients import Template

from ..types import LairRow, MapType, Move, Pokemon


class PokemonData:
    """极巨大冒险的数据文件：租借宝可梦、首领、图标、遭遇表、路上的事件。用到哪个文件才读哪个，只读一次。"""

    _DIRECTORY = Path(__file__).resolve().parents[2] / "data"
    _EVENTS_FILE = "lair_event_LUT.json"
    _LANGUAGE = "zh-Hans"
    # 中文名一样、样子不同的，在名字后面标出来：name_id 的结尾 → 标什么
    _FORMS: ClassVar[Mapping[str, str]] = {
        "-galar": "伽勒尔",
        "-alola": "阿罗拉",
        "-midday": "白昼",
        "-midnight": "黑夜",
        "-red-striped": "红条纹",
        "-blue-striped": "蓝条纹",
    }
    # 战斗中会变样子的（莫鲁贝可、谜拟丘、古月鸟、樱花儿），都按平常的样子算
    _BATTLE_FORM_SPECIES = (877, 778, 845, 421)
    # 基格尔德在游戏里的编号，数据文件里写的是 50% 形态的编号
    _ZYGARDE = (718, "zygarde-50")
    # 选首发的卡片、战斗菜单上，图标是大图里的几倍（720p），游戏画的时候是平滑的
    _ICON_SCALE = 4 / 3
    # 这种图标在别的分辨率上的样子：画面高度 → 大图里的几倍，一格直接放大、不平滑。
    # 1080p 上游戏是这样画的（2026-12-28 lite 的图上量的），所以另做一份，不拿 720p 的再放大：
    # 再平滑放大一次描边就糊了，狃拉这种又小又暗的图标认不出
    _SHARP_ICON_SCALES: ClassVar[Mapping[int, int]] = {1080: 2}
    # 战斗里按 Y 打开的宝可梦列表，对手卡片上的图标是大图里的几倍（720p）
    _OPPONENT_ICON_SCALE = 8 / 3
    # 除了普通、雌性、超极巨化，还会显示的样子：name_id → 大图里的名字
    _OTHER_ICONS: ClassVar[Mapping[str, tuple[str, ...]]] = {
        "zygarde-50": ("zygarde-10", "zygarde-complete"),
    }
    # 透明度超过它的像素才算图标，放大之后边上半透明的不要
    _MIN_ALPHA = 200

    @cached_property
    def rentals(self) -> Mapping[str, Pokemon]:
        """租借宝可梦：name_id → 宝可梦。"""
        return self._pokemon("rental_pokemon.json")

    @cached_property
    def bosses(self) -> Mapping[str, Pokemon]:
        """首领：name_id → 宝可梦。"""
        return self._pokemon("boss_pokemon.json")

    @cached_property
    def rental_card_names(self) -> tuple[str, ...]:
        """租借宝可梦在画面上写的名字，不带样子，同名的只写一次。"""
        return tuple(dict.fromkeys(pokemon.card_name for pokemon in self.rentals.values()))

    @cached_property
    def boss_card_names(self) -> tuple[str, ...]:
        """首领在画面上写的名字。"""
        return tuple(dict.fromkeys(pokemon.card_name for pokemon in self.bosses.values()))

    @cached_property
    def card_names(self) -> tuple[str, ...]:
        """能抓到的全部宝可梦在画面上写的名字：租借宝可梦和首领。"""
        return tuple(dict.fromkeys((*self.rental_card_names, *self.boss_card_names)))

    @cached_property
    def icons(self) -> Mapping[str, tuple[Template, ...]]:
        """租借宝可梦在选首发的卡片上的图标：name_id → 每种样子一张。"""
        return self._icons(self.rentals, self._ICON_SCALE, self._SHARP_ICON_SCALES)

    @cached_property
    def opponent_icons(self) -> Mapping[str, tuple[Template, ...]]:
        """租借宝可梦和首领在对手卡片上的图标：name_id → 每种样子一张。"""
        # 对手卡片上的图标在 1080p 上不是一格直接放大的（试过，分数更低），只做 720p 的
        return self._icons({**self.rentals, **self.bosses}, self._OPPONENT_ICON_SCALE, {})

    @cached_property
    def _screen_names(self) -> Mapping[str, str]:
        """游戏里写的名字和数据文件里不一样的：name_id → 游戏里写的。

        数据文件里是 PKHeX 的名字，例如死神棺在游戏里写的是「迭失棺」。
        """
        aliases = self._load("name_aliases.json")[self._LANGUAGE]
        return {name_id: names[0] for name_id, names in aliases.items()}

    @cached_property
    def rows(self) -> tuple[LairRow, ...]:
        """遭遇表，顺序和游戏里一样。"""
        return tuple(
            LairRow(row[0], row[1], row[2], row[4] != row[5], frozenset(filter(None, row[6:10])))
            for row in self._load("lair_pokemon.json")["rows"]
        )

    @cached_property
    def boss_by_species(self) -> Mapping[int, str]:
        """首领在游戏里的编号 → name_id。"""
        by_species = {boss.species: name_id for name_id, boss in self.bosses.items()}
        number, name_id = self._ZYGARDE
        return {**by_species, number: name_id}

    def pokemon(self, name_id: str) -> Pokemon:
        """按 name_id 取，先找租借宝可梦，再找首领。"""
        return self.rentals.get(name_id) or self.bosses[name_id]

    def find_boss(self, name: str) -> str | None:
        """中文名是 name 的首领的 name_id，没有是 None。"""
        return next((key for key, boss in self.bosses.items() if boss.name == name), None)

    def find_rental(self, name: str) -> str | None:
        """中文名是 name 的租借宝可梦的 name_id，没有是 None。"""
        return self._rental_names.get(name)

    def rental_id(self, row: LairRow) -> str:
        """遭遇表的一行是哪只租借宝可梦，返回 name_id。没有数据抛 LookupError。"""
        name_id = self._rental_ids.get((row.species, row.form))
        if name_id is None and (row.form == 0 or row.species in self._BATTLE_FORM_SPECIES):
            name_id = self._rental_ids_by_species.get(row.species)
        if name_id is None:
            raise LookupError(f"没有编号 {row.species}、样子 {row.form} 的租借宝可梦的数据")
        return name_id

    def max_move_rate(self, name_id: str) -> float:
        """对手用极巨招式的比例，实测的；出手太少的没有单独的数，首领、路上的对手各用一个合计。"""
        rates = self._max_move_rates
        if name_id in rates:
            return rates[name_id]
        return rates["首领" if name_id in self.bosses else "路上"]

    def events(self, map_type: MapType, layout: int) -> Mapping[str, list[str]]:
        """这种路线图、这个布局编号，路上知道的事件：位置 → 事件。

        位置是节点「层-列」，或者两个节点之间的一段路「层-列>层-列」，起点是「0-0」。
        事件是 scientist（研究员）、backpacker（背包客）、berry（树果）；没走过的位置不在里面。
        """
        return self._events.get(map_type, {}).get(str(layout), {})

    def save_events(
        self, map_type: MapType, layout: int, place: str, events: Sequence[str]
    ) -> None:
        """在 place 实际遇到了 events，什么都没有的是空的，写法见 events。

        事件表里没有这个位置的写进文件；有的核对一次，不一样只写警告，不改表。
        """
        known = self.events(map_type, layout).get(place)
        where = f"路线图 {map_type} 布局 {layout} 的 {place}"
        met = "、".join(events) or "没有事件"
        if known is None:
            places = self._events.setdefault(map_type, {}).setdefault(str(layout), {})
            places[place] = list(events)
            self._events[map_type][str(layout)] = dict(sorted(places.items()))
            text = json.dumps(self._events, ensure_ascii=False, indent=4)
            (self._DIRECTORY / self._EVENTS_FILE).write_text(text, encoding="utf-8")
            logging.info(f"事件表加上{where}：{met}")
        elif sorted(known) != sorted(events):
            logging.warning(f"事件表里{where}是{'、'.join(known) or '没有事件'}，实际是{met}")

    @cached_property
    def _rental_names(self) -> Mapping[str, str]:
        """租借宝可梦的中文名 → name_id。"""
        return {rental.name: name_id for name_id, rental in self.rentals.items()}

    @cached_property
    def _rental_ids(self) -> Mapping[tuple[int, int], str]:
        """（编号，样子）→ name_id，只有样子不是 0 的。数据文件里没写样子，用招式对。"""
        by_moves = {
            frozenset(move["id_num"] for move in raw["moves"] if move["id_num"]): name_id
            for name_id, raw in self._load("rental_pokemon.json").items()
        }
        return {
            (row.species, row.form): by_moves[row.moves]
            for row in self.rows
            if not row.is_boss and row.form and row.moves in by_moves
        }

    @cached_property
    def _rental_ids_by_species(self) -> Mapping[int, str]:
        return {pokemon.species: name_id for name_id, pokemon in self.rentals.items()}

    @cached_property
    def _max_move_rates(self) -> Mapping[str, float]:
        return self._load("max_move_rate.json")

    @cached_property
    def _events(self) -> dict[str, dict[str, dict[str, list[str]]]]:
        return self._load(self._EVENTS_FILE)

    def _icons(
        self, name_ids: Iterable[str], scale: float, sharp: Mapping[int, int]
    ) -> dict[str, tuple[Template, ...]]:
        """name_ids 每一只的图标：name_id → 每种样子（普通、雌性、超极巨化）一张。scale、sharp 见 _icon。"""
        sheet = cv2.imread(
            str(self._DIRECTORY / "pokemon_sprites/PokemonSprites.png"), cv2.IMREAD_UNCHANGED
        )
        if sheet is None:
            raise FileNotFoundError("读不出 pokemon_sprites/PokemonSprites.png")
        sprites = self._load("pokemon_sprites/PokemonSprites.json")
        aliases = self._load("pokemon_sprites/slug_aliases.json")
        height, width = sprites["spriteHeight"], sprites["spriteWidth"]
        places = sprites["spriteLocations"]
        icons: dict[str, tuple[Template, ...]] = {}
        for name_id in name_ids:
            slug = aliases.get(name_id, name_id)
            # 在 aliases 里的，name_id 本身就分了样子，雌性的是另一只
            forms = [slug, f"{slug}-gmax", *([] if name_id in aliases else [f"{slug}-f"])]
            forms += self._OTHER_ICONS.get(name_id, ())
            icons[name_id] = tuple(
                self._icon(sheet[top : top + height, left : left + width], scale, sharp)
                for top, left in (
                    (places[form]["top"], places[form]["left"]) for form in forms if form in places
                )
            )
        return icons

    @classmethod
    def _icon(cls, cell: np.ndarray, scale: float, sharp: Mapping[int, int]) -> Template:
        """大图里的一格做成图标：720p 上平滑放大 scale 倍；sharp 里的分辨率（画面高度 → 倍数）各做一份不平滑放大的。"""
        return Template(
            cls._enlarge(cell, scale, cv2.INTER_LINEAR),
            {
                height: cls._enlarge(cell, times, cv2.INTER_NEAREST)
                for height, times in sharp.items()
            },
        )

    @classmethod
    def _enlarge(cls, cell: np.ndarray, scale: float, interpolation: int) -> np.ndarray:
        """大图里的一格放大 scale 倍，裁掉四周透明的。"""
        icon = cv2.resize(cell, None, fx=scale, fy=scale, interpolation=interpolation)
        icon[:, :, 3] = np.where(icon[:, :, 3] > cls._MIN_ALPHA, 255, 0)
        left, top, width, height = cv2.boundingRect(icon[:, :, 3])
        return icon[top : top + height, left : left + width]

    def _pokemon(self, file: str) -> dict[str, Pokemon]:
        """读 file 里的宝可梦，中文名和游戏里写的不一样的，换成游戏里写的。"""
        raws = self._load(file)
        for name_id in raws.keys() & self._screen_names.keys():
            raws[name_id]["names"][self._LANGUAGE] = self._screen_names[name_id]
        return {name_id: self._create(raw) for name_id, raw in raws.items()}

    def _create(self, raw: Mapping[str, Any]) -> Pokemon:
        name_id: str = raw["name_id"]
        name: str = raw["names"][self._LANGUAGE]
        form = next((form for end, form in self._FORMS.items() if name_id.endswith(end)), None)
        return Pokemon(
            name_id=name_id,
            name=name if form is None else f"{name}（{form}）",
            species=raw["id_num"],
            ability=raw["ability_name_id"],
            card_name=name,
            type_ids=tuple(raw["type_ids"]),
            level=raw["level"],
            base_stats=self._numbers(raw["base_stats"]),
            # 数据文件里统一写的 15；极巨大冒险里每只有 4 项是 31，读到的每一项的中位数也是 31
            ivs=(31,) * 6,
            evs=self._numbers(raw["evs"]),
            nature=self._numbers(raw["nature"]),
            moves=tuple(self._move(move) for move in raw["moves"]),
            max_moves=tuple(self._move(move) for move in raw["max_moves"]),
        )

    @classmethod
    def _move(cls, raw: Mapping[str, Any]) -> Move:
        return Move(
            name_id=raw["name_id"],
            name=raw["names"][cls._LANGUAGE],
            type_id=raw["type_id"],
            category=raw["category"],
            base_power=raw["base_power"],
            correction=raw["correction_factor"],
            accuracy=raw["accuracy"],
            is_spread=raw["is_spread"],
        )

    @staticmethod
    def _numbers(value: Any) -> tuple:
        """数据文件里的数组，有的外面包了一层 py/tuple。"""
        return tuple(value["py/tuple"] if isinstance(value, dict) else value)

    def _load(self, name: str) -> dict[str, Any]:
        return json.loads((self._DIRECTORY / name).read_text(encoding="utf-8"))
