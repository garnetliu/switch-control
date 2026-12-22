"""篮子前的对话：问要不要领走、领走了、捐了、没有蛋了。"""

from .basket_donated import BasketDonated
from .basket_egg_choice import BasketEggChoice
from .basket_nothing import BasketNothing
from .basket_taken import BasketTaken

__all__ = [
    "BasketDonated",
    "BasketEggChoice",
    "BasketNothing",
    "BasketTaken",
]
