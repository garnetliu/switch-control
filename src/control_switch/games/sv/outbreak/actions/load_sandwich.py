import json
from functools import cache
from importlib.resources import files

from ..types import Sandwich


@cache
def _recipes() -> list[dict]:
    return json.loads(
        files("control_switch.games.sv.data").joinpath("sandwiches.json").read_text("utf-8")
    )


def load_sandwich(power: str, pokemon_type: str) -> Sandwich:
    """从 data/sandwiches.json 找出有 power 这种食力、属性是 pokemon_type 的三明治。没有抛 ValueError。

    调味料放「必须的秘传」和「另一个秘传」里的第一种；不加别的调料做不出来的，再加「还要加的调料」里的第一种。
    """
    for recipe in _recipes():
        if power in recipe["effects"] and recipe["type"] == pokemon_type:
            condiments = [recipe["required_herba"], recipe["other_herba"][0]]
            condiments += recipe["extra_condiments"][:1]
            return Sandwich(recipe["filling"], tuple(condiments), tuple(recipe["effects"]))
    raise ValueError(f"data/sandwiches.json 里没有{pokemon_type}属性、带{power}的三明治")
