"""FastAPI dependencies, template helpers, and session-level utilities."""

from collections.abc import Iterable
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Any

from fastapi import Depends, Request
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from app.core.config import settings
from app.database import get_db
from app.models import User


templates = Jinja2Templates(directory="templates")
BJ_TZ = timezone(timedelta(hours=8), name="Asia/Shanghai")
STATUS_LABELS = {
    "pending": "待处理",
    "preparing": "制作中",
    "delivering": "配送中",
    "completed": "已完成",
    "cancelled": "已取消",
}


def money(value: Decimal | float | int | str | None) -> str:
    """将金额统一格式化为两位小数字符串，供 Jinja2 模板直接调用。"""

    if value is None:
        return "0.00"
    return f"{Decimal(str(value)):.2f}"


templates.env.filters["money"] = money


def status_label(value: str | None) -> str:
    """Map internal order status codes to user-facing Chinese labels."""

    if value is None:
        return ""
    return STATUS_LABELS.get(value, value)


def bj_datetime(value: datetime | None, fmt: str = "%Y-%m-%d %H:%M") -> str:
    """Render datetimes in Beijing time for all user-facing pages.

    Stored naive datetimes are treated as UTC because the project has been writing
    `datetime.utcnow()` into the database.
    """

    if value is None:
        return "-"
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(BJ_TZ).strftime(fmt)


templates.env.filters["status_label"] = status_label
templates.env.filters["bj_datetime"] = bj_datetime


def get_current_user(request: Request, db: Session = Depends(get_db)) -> User | None:
    """从 Session 中恢复当前登录用户。

    如果 Session 中的 user_id 已失效，顺手清理会话，避免后续页面出现“伪登录态”。
    """

    user_id = request.session.get("user_id")
    if not user_id:
        return None

    user = db.get(User, user_id)
    if user is None or not user.is_active:
        request.session.clear()
        return None
    return user


def flash(request: Request, message: str, category: str = "info") -> None:
    """向 Session 写入一次性提示消息。"""

    flashes = list(request.session.get("_flashes", []))
    flashes.append({"message": message, "category": category})
    request.session["_flashes"] = flashes


def pop_flashes(request: Request) -> list[dict[str, str]]:
    """读取并清空一次性提示消息。"""

    flashes = list(request.session.get("_flashes", []))
    request.session["_flashes"] = []
    return flashes


def get_cart_count(request: Request) -> int:
    """统计当前 Session 购物车中的商品总件数。"""

    return sum(int(item.get("quantity", 0)) for item in request.session.get("cart", []))


def render(
    request: Request,
    name: str,
    context: dict[str, Any],
    current_user: User | None = None,
):
    """统一渲染模板，自动补齐全站都需要的上下文。"""

    final_context = {
        "request": request,
        "title": context.get("title", settings.app_name),
        "app_name": settings.app_name,
        "current_user": current_user,
        "flashes": pop_flashes(request),
        "cart_count": get_cart_count(request),
    }
    final_context.update(context)
    return templates.TemplateResponse(name=name, request=request, context=final_context)


def redirect(url: str, status_code: int = 303) -> RedirectResponse:
    """统一使用 303 重定向，避免 POST 后刷新产生重复提交。"""

    return RedirectResponse(url=url, status_code=status_code)


def ensure_logged_in(request: Request, current_user: User | None) -> RedirectResponse | None:
    """顾客端页面的登录态守卫。"""

    if current_user is None:
        flash(request, "请先登录后再继续操作。", "warning")
        return redirect("/auth/login")
    return None


def ensure_manager(request: Request, current_user: User | None) -> RedirectResponse | None:
    """后台页面守卫：要求已登录且角色为经理。"""

    if current_user is None:
        flash(request, "请先登录经理账号。", "warning")
        return redirect("/auth/login")
    if current_user.role != "manager":
        flash(request, "只有经理账号可以访问后台。", "danger")
        return redirect("/")
    return None


def normalize_ids(values: Iterable[str]) -> list[int]:
    """把表单中的 ID 列表清洗成去重后的整数列表。

    表单多选框经常会带空字符串或重复值，这里统一做一次清洗，
    后续业务代码只处理合法整数 ID。
    """

    result: list[int] = []
    seen: set[int] = set()
    for value in values:
        if not value or not str(value).isdigit():
            continue
        normalized = int(value)
        if normalized not in seen:
            seen.add(normalized)
            result.append(normalized)
    return result
