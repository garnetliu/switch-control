"""BasketTaken：领走了一个蛋。"""

from .basket_page import BasketPage


class BasketTaken(BasketPage):
    """「已领走蛋。」：看到这句才算收下了一个。"""

    description = "已领走蛋"
    LINE = BasketPage.FIRST_LINE
    TEXTS = ("已领走蛋",)
