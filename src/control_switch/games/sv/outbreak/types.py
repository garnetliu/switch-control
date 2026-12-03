"""大量出现刷闪用到的类型。"""

from dataclasses import dataclass
from typing import NamedTuple

from control_switch.clients import PokemonRecord


class Outbreak(NamedTuple):
    """存档里的一个大量出现。"""

    # 在哪张地图（「帕底亚」「北上乡」「蓝莓学园」），number 是这张地图的第几个（从 0 数）
    region: str
    number: int
    # 种类的简体中文名，形态编号
    species: str
    form: int
    # 在地图上发现了没有（没发现时地图上显示问号）
    found: bool
    # 击败了几只，一共几只
    knockouts: int
    total: int
    # 中心的坐标 x、y、z
    center: tuple[float, float, float]


class Sandwich(NamedTuple):
    """一个自由模式的三明治：一份馅料和要放的调味料。"""

    filling: str
    condiments: tuple[str, ...]
    # 吃了会有的三种食力，比如 ("闪耀力", "称号力", "小小力")
    effects: tuple[str, ...]


@dataclass(frozen=True)
class Pokemon:
    """存档里身边的一只宝可梦（read_overworld 读到的）。"""

    # 全国图鉴编号（不是存档里种类块用的游戏内部编号）、简体中文的种类名、形态编号
    species: int
    name: str
    form: int
    shiny: bool
    # 简体中文的性格
    nature: str
    # 加密常数：抓到之后还是这个数，用它认是不是同一只
    ec: int
    # 全部证章和奖章的名字，用「、」隔开，没有是空的
    ribbons: str
    # 体型（PK9 的 Scale，0~255）
    scale: int
    # 存档时它所在的 x、y、z
    position: tuple[float, float, float]
    # 个体值：HP、攻击、防御、特攻、特防、速度
    ivs: tuple[int, ...]

    @classmethod
    def from_record(cls, record: PokemonRecord, position: tuple[float, float, float]) -> "Pokemon":
        """PKHeX 解析出的一只 PK9 加上它的坐标，转成 Pokemon。没有体型（不是 PK9）抛 RuntimeError。"""
        if record.scale is None:
            raise RuntimeError(f"PK9 应该有体型，PKHeX 返回的没有：{record}")
        return cls(
            species=record.species,
            name=record.name,
            form=record.form,
            shiny=record.shiny,
            nature=record.nature,
            ec=record.ec,
            ribbons=record.ribbons,
            scale=record.scale,
            position=position,
            ivs=record.ivs,
        )


@dataclass(frozen=True)
class BallChange:
    """改球时找到的那一只：在连着放的几只里是第几只（从 0 数）、种类名、原来的球。"""

    index: int
    name: str
    ball: str


def describe(pokemon: Pokemon) -> str:
    """一只宝可梦写成一句话，推送和日志用：闪光、种类、形态、性格、个体、奖章、体型。"""
    return (
        f"{'闪光' if pokemon.shiny else ''}{pokemon.name}（形态 {pokemon.form}，{pokemon.nature}，"
        f"个体 {'/'.join(map(str, pokemon.ivs))}，奖章：{pokemon.ribbons or '没有'}，"
        f"体型：{pokemon.scale}）"
    )
