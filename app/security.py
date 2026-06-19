"""Password hashing and order-number generation helpers."""

from datetime import datetime, timedelta, timezone
from secrets import randbelow

from passlib.context import CryptContext


pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def hash_password(password: str) -> str:
    """生成 bcrypt 哈希，数据库中只保存哈希值。"""

    return pwd_context.hash(password)


def verify_password(plain_password: str, password_hash: str) -> bool:
    """校验用户输入密码与数据库哈希是否匹配。"""

    return pwd_context.verify(plain_password, password_hash)


def generate_order_no() -> str:
    """生成订单号。

    订单号由时间戳和 6 位随机数拼接而成：
    - 时间戳便于人工排查；
    - 随机尾号降低同秒下单时的冲突概率。
    """

    random_suffix = randbelow(900000) + 100000
    beijing_now = datetime.now(timezone(timedelta(hours=8), name="Asia/Shanghai"))
    return f"FF{beijing_now:%Y%m%d%H%M%S}{random_suffix}"
