"""菜单浏览与加入购物车路由。"""

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session, selectinload

from app.database import get_db
from app.dependencies import ensure_logged_in, flash, get_current_user, normalize_ids, redirect, render
from app.models import ComboType, Dish
from app.services import (
    append_cart_item,
    build_combo_cart_item,
    build_dish_cart_item,
    build_drink_cart_item,
    get_catalog_data,
    parse_positive_int,
)


router = APIRouter(prefix="/menu", tags=["menu"])


@router.get("")
@router.get("/")
def menu_page(
    request: Request,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """顾客端菜单首页。"""

    guard = ensure_logged_in(request, current_user)
    if guard is not None:
        return guard

    context = get_catalog_data(db)
    context["title"] = "菜单浏览"
    return render(request, "menu.html", context, current_user=current_user)


@router.post("/add-dish")
async def add_dish(
    request: Request,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """把单点菜品加入购物车。"""

    guard = ensure_logged_in(request, current_user)
    if guard is not None:
        return guard

    form = await request.form()
    try:
        dish_id = parse_positive_int(form.get("dish_id"), "菜品编号")
        quantity = parse_positive_int(form.get("quantity", 1), "菜品数量")
        condiment_ids = normalize_ids(form.getlist("condiment_ids"))
        item = build_dish_cart_item(db, dish_id, quantity, condiment_ids)
    except ValueError as exc:
        flash(request, str(exc), "danger")
        return redirect("/menu")

    append_cart_item(request, item)
    flash(request, "菜品已加入购物车。", "success")
    return redirect("/menu")


@router.post("/add-drink")
async def add_drink(
    request: Request,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """把饮料加入购物车。"""

    guard = ensure_logged_in(request, current_user)
    if guard is not None:
        return guard

    form = await request.form()
    try:
        drink_id = parse_positive_int(form.get("drink_id"), "饮料编号")
        quantity = parse_positive_int(form.get("quantity", 1), "饮料数量")
        item = build_drink_cart_item(db, drink_id, quantity)
    except ValueError as exc:
        flash(request, str(exc), "danger")
        return redirect("/menu")

    append_cart_item(request, item)
    flash(request, "饮料已加入购物车。", "success")
    return redirect("/menu")


@router.get("/combo/{combo_id}")
def combo_builder(
    combo_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """展示套餐定制页。"""

    guard = ensure_logged_in(request, current_user)
    if guard is not None:
        return guard

    combo = db.query(ComboType).filter(ComboType.id == combo_id, ComboType.is_available == True).first()
    if combo is None:
        flash(request, "套餐不存在或已停用。", "danger")
        return redirect("/menu")

    dishes = (
        db.query(Dish)
        .options(selectinload(Dish.condiments))
        .filter(Dish.is_available == True)
        .order_by(Dish.category, Dish.id)
        .all()
    )
    return render(
        request,
        "combo_builder.html",
        {
            "title": f"定制{combo.name}",
            "combo": combo,
            "dishes": dishes,
        },
        current_user=current_user,
    )


@router.post("/add-combo/{combo_id}")
async def add_combo(
    combo_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """把定制套餐加入购物车。"""

    guard = ensure_logged_in(request, current_user)
    if guard is not None:
        return guard

    form = await request.form()
    condiment_map: dict[int, list[int]] = {}
    for key in form.keys():
        if key.startswith("dish_") and key.endswith("_condiments"):
            parts = key.split("_")
            if len(parts) >= 3 and parts[1].isdigit():
                condiment_map[int(parts[1])] = normalize_ids(form.getlist(key))

    try:
        quantity = parse_positive_int(form.get("quantity", 1), "套餐数量")
        selected_dish_ids = normalize_ids(form.getlist("dish_ids"))
        item = build_combo_cart_item(db, combo_id, quantity, selected_dish_ids, condiment_map)
    except ValueError as exc:
        flash(request, str(exc), "danger")
        return redirect(f"/menu/combo/{combo_id}")

    append_cart_item(request, item)
    flash(request, "套餐已加入购物车。", "success")
    return redirect("/cart")
