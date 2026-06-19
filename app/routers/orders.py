"""顾客订单列表、详情与取消订单路由。"""

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session, joinedload, selectinload

from app.database import get_db
from app.dependencies import ensure_logged_in, flash, get_current_user, redirect, render
from app.models import Order, OrderCombo, OrderComboDish, OrderComboDishCondiment, OrderDish, OrderDishCondiment, OrderDrink


router = APIRouter(prefix="/orders", tags=["orders"])


def get_user_order(db: Session, order_id: int, user_id: int) -> Order | None:
    """读取当前顾客可访问的单笔订单及其完整明细。"""

    return (
        db.query(Order)
        .options(
            joinedload(Order.branch),
            selectinload(Order.order_dishes).joinedload(OrderDish.dish),
            selectinload(Order.order_dishes).selectinload(OrderDish.condiments).joinedload(OrderDishCondiment.condiment),
            selectinload(Order.order_drinks).joinedload(OrderDrink.drink),
            selectinload(Order.order_combos).joinedload(OrderCombo.combo_type),
            selectinload(Order.order_combos).selectinload(OrderCombo.combo_dishes).joinedload(OrderComboDish.dish),
            selectinload(Order.order_combos)
            .selectinload(OrderCombo.combo_dishes)
            .selectinload(OrderComboDish.condiments)
            .joinedload(OrderComboDishCondiment.condiment),
        )
        .filter(Order.id == order_id, Order.user_id == user_id)
        .first()
    )


@router.get("")
@router.get("/")
def order_list(
    request: Request,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """订单列表页。"""

    guard = ensure_logged_in(request, current_user)
    if guard is not None:
        return guard

    orders = (
        db.query(Order)
        .options(joinedload(Order.branch))
        .filter(Order.user_id == current_user.id)
        .order_by(Order.created_at.desc())
        .all()
    )
    return render(
        request,
        "orders.html",
        {
            "title": "我的订单",
            "orders": orders,
        },
        current_user=current_user,
    )


@router.get("/{order_id}")
def order_detail(
    order_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """订单详情页。"""

    guard = ensure_logged_in(request, current_user)
    if guard is not None:
        return guard

    order = get_user_order(db, order_id, current_user.id)
    if order is None:
        flash(request, "订单不存在。", "danger")
        return redirect("/orders")
    return render(
        request,
        "order_detail.html",
        {
            "title": "订单详情",
            "order": order,
        },
        current_user=current_user,
    )


@router.post("/{order_id}/cancel")
def cancel_order(
    order_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """顾客主动取消尚未完成的订单。"""

    guard = ensure_logged_in(request, current_user)
    if guard is not None:
        return guard

    order = db.query(Order).filter(Order.id == order_id, Order.user_id == current_user.id).first()
    if order is None:
        flash(request, "订单不存在。", "danger")
        return redirect("/orders")
    if order.status not in {"pending", "preparing"}:
        flash(request, "当前订单状态不允许取消。", "danger")
        return redirect(f"/orders/{order.id}")

    order.status = "cancelled"
    db.commit()
    flash(request, "订单已取消。", "success")
    return redirect(f"/orders/{order.id}")
