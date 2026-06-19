"""购物车与结算路由。"""

from fastapi import APIRouter, Depends, Form, Request
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import ensure_logged_in, flash, get_current_user, redirect, render
from app.models import Branch
from app.services import (
    cart_total,
    clear_cart,
    create_order_from_cart,
    get_cart,
    parse_positive_int,
    remove_cart_item,
    update_cart_quantities,
)


router = APIRouter(prefix="/cart", tags=["cart"])


@router.get("")
@router.get("/")
def cart_page(request: Request, current_user=Depends(get_current_user)):
    """展示购物车明细。"""

    guard = ensure_logged_in(request, current_user)
    if guard is not None:
        return guard

    cart = get_cart(request)
    return render(
        request,
        "cart.html",
        {
            "title": "购物车",
            "cart": cart,
            "cart_total_amount": cart_total(cart),
        },
        current_user=current_user,
    )


@router.post("/update")
async def update_cart(
    request: Request,
    current_user=Depends(get_current_user),
):
    """批量更新购物车数量。"""

    guard = ensure_logged_in(request, current_user)
    if guard is not None:
        return guard

    form = await request.form()
    quantities: dict[str, int] = {}
    for key, value in form.multi_items():
        if key.startswith("quantity_"):
            row_id = key.replace("quantity_", "", 1)
            try:
                quantities[row_id] = max(0, int(value))
            except (TypeError, ValueError):
                quantities[row_id] = 1
    update_cart_quantities(request, quantities)
    flash(request, "购物车已更新。", "success")
    return redirect("/cart")


@router.post("/remove/{row_id}")
def remove_from_cart(
    row_id: str,
    request: Request,
    current_user=Depends(get_current_user),
):
    """删除单个购物车行。"""

    guard = ensure_logged_in(request, current_user)
    if guard is not None:
        return guard

    remove_cart_item(request, row_id)
    flash(request, "已移除该商品。", "info")
    return redirect("/cart")


@router.post("/clear")
def clear_cart_route(request: Request, current_user=Depends(get_current_user)):
    """清空购物车。"""

    guard = ensure_logged_in(request, current_user)
    if guard is not None:
        return guard

    clear_cart(request)
    flash(request, "购物车已清空。", "info")
    return redirect("/cart")


@router.get("/checkout")
def checkout_page(
    request: Request,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """展示结算页。"""

    guard = ensure_logged_in(request, current_user)
    if guard is not None:
        return guard

    cart = get_cart(request)
    if not cart:
        flash(request, "购物车为空，请先选择商品。", "warning")
        return redirect("/menu")

    branches = db.query(Branch).filter(Branch.is_active == True).order_by(Branch.id).all()
    return render(
        request,
        "checkout.html",
        {
            "title": "提交订单",
            "cart": cart,
            "branches": branches,
            "cart_total_amount": cart_total(cart),
        },
        current_user=current_user,
    )


@router.post("/checkout")
def submit_order(
    request: Request,
    branch_id: int = Form(...),
    remark: str = Form(""),
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """把购物车提交成订单。"""

    guard = ensure_logged_in(request, current_user)
    if guard is not None:
        return guard

    try:
        normalized_branch_id = parse_positive_int(branch_id, "分店编号")
        order = create_order_from_cart(db, current_user.id, normalized_branch_id, remark, get_cart(request))
    except ValueError as exc:
        flash(request, str(exc), "danger")
        return redirect("/cart/checkout")

    clear_cart(request)
    flash(request, f"订单提交成功，订单号：{order.order_no}。", "success")
    return redirect(f"/orders/{order.id}")
