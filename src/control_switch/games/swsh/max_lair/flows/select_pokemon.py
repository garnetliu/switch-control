"""SelectPokemon：一局结束，查抓到的宝可梦有没有闪光。"""

from control_switch.flows import Flow

from ..clients import MaxLairSwitch
from ..session import MaxLairSession


class SelectPokemon(Flow[MaxLairSession, MaxLairSwitch, str | None]):
    """有闪光就带走，没有就不带，发这一局的战报。接着打下一局返回 join，不打了返回 None。"""

    def run(self) -> str | None:
        raise NotImplementedError("select_pokemon 还没写")
