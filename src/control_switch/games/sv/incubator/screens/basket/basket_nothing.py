"""BasketNothing：篮子里没有蛋了。"""

from .basket_page import BasketPage


class BasketNothing(BasketPage):
    """「里面似乎还什么都没有。」（一开始就是空的）或者「里面似乎已经什么都没有了。」（最后一个处理完），按 A 关掉。

    两句只差一两个字，OCR 允许错一个字分不开；处理一样，认第二行的「什么都没有」。
    """

    description = "篮子里什么都没有了"
    LINE = BasketPage.SECOND_LINE
    TEXTS = ("什么都没有",)
    # 刚开始和篮子说话时等它或者问要不要领走，按了这么久都没有就是没站在篮子前
    timeout = 10.0
