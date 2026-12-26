"""Check：看身边有没有闪光，没有就开收一次野餐让它们重新生成。"""

import logging
from typing import ClassVar

from control_switch.clients import Gender, ParsedPokemon, Screenshot, Switch
from control_switch.flows import Flow
from control_switch.games.sv.flows import (
    CloseMainMenu,
    ClosePicnic,
    OpenMainMenu,
    OpenMap,
    OpenPicnic,
    SaveGame,
)
from control_switch.games.sv.screens import Map

from ..clients import (
    DESTINATION,
    DESTINATION_SHOWN,
    OVERWORLD,
    PLAY_TIME,
    Player,
    Position,
    SaveBlocks,
)
from ..session import OutbreakSession


class Check(Flow[OutbreakSession, Switch, str | None]):
    """开主菜单，等 SPAWN_SECONDS 秒让身边的宝可梦生成，存档，读身边的宝可梦，返回下一步。要从野外或者主菜单开始。

    - 有闪光：把地图上的目的地标记设到第一只闪光站的位置，再存档让标记留下来，关主菜单、打开地图放到最大，
      截图上从人朝闪光的方向画一个箭头，和这只的名字、公母、体型一起发到 Discord，返回 None（脚本结束）。
      地图开着不关。闪光离人太近时，回到野外游戏就算到了目的地，标记会消失，所以另外画箭头。
    - 没有，三明治过期了：返回 sandwich，主菜单开着，sandwich 从这里直接开野餐。
    - 没有：从主菜单直接开野餐再结束，身边的宝可梦重新生成，回到野外，返回 check。
    """

    # 开主菜单后等几秒再存档：主菜单开着时身边的宝可梦还在生成。
    # living 上量过：不等时每轮读到 4～15 只，等 6 秒后连续每轮都是 15 只
    SPAWN_SECONDS = 6.0
    # 通知里的公母
    GENDER_NAMES: ClassVar[dict[Gender, str]] = {
        Gender.MALE: "公",
        Gender.FEMALE: "母",
        Gender.GENDERLESS: "没有性别",
    }

    def __init__(self, sw: OutbreakSession, switch: Switch) -> None:
        super().__init__(sw, switch)
        # OutbreakScript 要读内存，没有内存的机器开设备之后就停了
        assert switch.memory is not None
        self._memory = switch.memory

    def run(self) -> str | None:
        # 身边的宝可梦、游戏时间都是存档时才写进存档块
        OpenMainMenu(self._sw, self._switch).run()
        self._sw.pause(self.SPAWN_SECONDS)
        SaveGame(self._sw, self._switch).run()
        blocks = SaveBlocks.locate(self._memory, self._sw.pkhex, self._sw.config.block_pointer)
        slots = blocks.read(OVERWORLD)
        parsed = self._sw.pkhex.parse_pokemon([slot.pokemon for slot in slots])
        nearby = [
            (pokemon, slot.position)
            for pokemon, slot in zip(parsed, slots, strict=True)
            if pokemon.species != 0
        ]
        logging.info(
            f"身边 {len(nearby)} 只："
            + "、".join(("闪光" if pokemon.shiny else "") + pokemon.name for pokemon, _ in nearby)
        )
        shinies = [(pokemon, position) for pokemon, position in nearby if pokemon.shiny]
        if shinies:
            self._report(blocks, *shinies[0])
            return None
        if self._sw.run_file.sandwich_expired(
            self._switch.name, blocks.read(PLAY_TIME), self._sw.config.sandwich_seconds
        ):
            return "sandwich"
        OpenPicnic(self._sw, self._switch).run()
        ClosePicnic(self._sw, self._switch).run()
        return "check"

    def _report(self, blocks: SaveBlocks, pokemon: ParsedPokemon, position: Position) -> None:
        """目的地标记设到闪光的位置，存档，打开地图截图、画上闪光的方向，发通知。"""
        gender = self.GENDER_NAMES[pokemon.gender]
        ribbons = pokemon.ribbons or "没有"
        logging.info(
            f"找到闪光：{pokemon.name}，{gender}，体型 {pokemon.scale}，证章 {ribbons}，位置 {position}"
        )
        blocks.write(DESTINATION, position)
        blocks.write(DESTINATION_SHOWN, True)
        SaveGame(self._sw, self._switch).run()
        CloseMainMenu(self._sw, self._switch).run()
        OpenMap(self._sw, self._switch).run()
        player = Player(self._memory, self._sw.config.player_pointer).position()
        # 地图北朝上：x 变大往右（东），z 变大往下（南）
        direction = (position[0] - player[0], position[2] - player[2])
        map_picture = (
            Screenshot(self._switch.image_source.grab())
            .with_arrow(Map.PLAYER, direction, Map.ARROW_LENGTH)
            .jpeg()
        )
        self._sw.discord.send(
            f"{self._switch.name} 大量出现刷到闪光的{pokemon.name}（{gender}，体型 {pokemon.scale}，证章 {ribbons}）。"
            "地图上的目的地标记设在它的位置，红色箭头指着它的方向，已经存档，脚本停了。",
            everyone=True,
            images=(map_picture,),
        )
