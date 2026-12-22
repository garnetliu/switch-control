"""BasketDonated：把蛋捐给了学院。"""

from .basket_page import BasketPage


class BasketDonated(BasketPage):
    """「已将蛋捐赠给学院。」：不要的蛋捐掉了。"""

    description = "已将蛋捐赠给学院"
    LINE = BasketPage.FIRST_LINE
    TEXTS = ("已将蛋捐赠给学院",)
