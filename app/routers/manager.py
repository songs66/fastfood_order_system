"""经理后台路由。"""

from datetime import date, datetime
from decimal import Decimal, InvalidOperation

from fastapi import APIRouter, Depends, Form, Request
from sqlalchemy.orm import Session, joinedload, selectinload

from app.database import get_db
from app.dependencies import STATUS_LABELS, ensure_manager, flash, get_current_user, normalize_ids, redirect, render
from app.models import Branch, ComboType, Condiment, DailySoup, DiscountRule, Dish, Drink, Order
from app.services import get_sales_summary


router = APIRouter(prefix="/manager", tags=["manager"])

# 后台只能沿着业务允许的方向修改订单状态，防止已完成订单被随意改回“待处理”。
ALLOWED_STATUS_TRANSITIONS = {
    "pending": {"pending", "preparing", "cancelled"},
    "preparing": {"preparing", "delivering", "cancelled"},
    "delivering": {"delivering", "completed"},
    "completed": {"completed"},
    "cancelled": {"cancelled"},
}
STATUS_OPTIONS = ["pending", "preparing", "delivering", "completed", "cancelled"]


def parse_decimal(value: str, field_name: str) -> Decimal:
    """把金额类字符串解析成 Decimal。"""

    try:
        return Decimal(value.strip())
    except (AttributeError, InvalidOperation) as exc:
        raise ValueError(f"{field_name}格式不正确。") from exc


def parse_date(value: str, field_name: str) -> date:
    """把日期字符串解析成 date。"""

    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{field_name}格式不正确，请使用 YYYY-MM-DD。") from exc


def clean_required_text(value: str, field_name: str) -> str:
    """清洗必填文本字段。"""

    normalized = value.strip()
    if not normalized:
        raise ValueError(f"{field_name}不能为空。")
    return normalized


@router.get("")
@router.get("/")
def dashboard(
    request: Request,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """后台首页。"""

    guard = ensure_manager(request, current_user)
    if guard is not None:
        return guard

    summary = get_sales_summary(db)
    recent_orders = (
        db.query(Order)
        .options(joinedload(Order.user), joinedload(Order.branch))
        .order_by(Order.created_at.desc())
        .limit(10)
        .all()
    )
    return render(
        request,
        "manager/dashboard.html",
        {
            "title": "经理后台",
            "summary": summary,
            "recent_orders": recent_orders,
        },
        current_user=current_user,
    )


@router.get("/catalog")
def catalog_page(
    request: Request,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """基础数据维护页。"""

    guard = ensure_manager(request, current_user)
    if guard is not None:
        return guard

    dishes = db.query(Dish).options(selectinload(Dish.condiments)).order_by(Dish.id).all()
    return render(
        request,
        "manager/catalog.html",
        {
            "title": "基础数据维护",
            "branches": db.query(Branch).order_by(Branch.id).all(),
            "dishes": dishes,
            "drinks": db.query(Drink).order_by(Drink.id).all(),
            "combos": db.query(ComboType).order_by(ComboType.id).all(),
            "condiments": db.query(Condiment).order_by(Condiment.id).all(),
            "soups": db.query(DailySoup).options(joinedload(DailySoup.branch)).order_by(DailySoup.supply_date.desc()).all(),
        },
        current_user=current_user,
    )


@router.post("/branches")
def create_branch(
    request: Request,
    name: str = Form(...),
    address: str = Form(...),
    phone: str = Form(""),
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """新增分店。"""

    guard = ensure_manager(request, current_user)
    if guard is not None:
        return guard

    try:
        branch_name = clean_required_text(name, "分店名称")
        branch_address = clean_required_text(address, "分店地址")
    except ValueError as exc:
        flash(request, str(exc), "danger")
        return redirect("/manager/catalog")

    if db.query(Branch).filter(Branch.name == branch_name).first():
        flash(request, "分店名称已存在。", "danger")
        return redirect("/manager/catalog")

    db.add(Branch(name=branch_name, address=branch_address, phone=phone.strip() or None))
    db.commit()
    flash(request, "分店已新增。", "success")
    return redirect("/manager/catalog")


@router.post("/branches/{branch_id}/toggle")
def toggle_branch(
    branch_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """启用/停用分店。"""

    guard = ensure_manager(request, current_user)
    if guard is not None:
        return guard

    branch = db.get(Branch, branch_id)
    if branch is None:
        flash(request, "分店不存在。", "danger")
        return redirect("/manager/catalog")

    branch.is_active = not branch.is_active
    db.commit()
    flash(request, "分店状态已更新。", "success")
    return redirect("/manager/catalog")


@router.post("/soups")
def create_soup(
    request: Request,
    branch_id: int = Form(...),
    soup_name: str = Form(...),
    supply_date: str = Form(...),
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """新增分店当日汤品。"""

    guard = ensure_manager(request, current_user)
    if guard is not None:
        return guard

    try:
        normalized_soup_name = clean_required_text(soup_name, "汤品名称")
        soup_date = parse_date(supply_date, "供应日期")
    except ValueError as exc:
        flash(request, str(exc), "danger")
        return redirect("/manager/catalog")

    if db.query(DailySoup).filter(DailySoup.branch_id == branch_id, DailySoup.supply_date == soup_date).first():
        flash(request, "该分店当天的汤品已经录入过了。", "danger")
        return redirect("/manager/catalog")

    db.add(DailySoup(branch_id=branch_id, soup_name=normalized_soup_name, supply_date=soup_date))
    db.commit()
    flash(request, "当日汤品已新增。", "success")
    return redirect("/manager/catalog")


@router.post("/dishes")
def create_dish(
    request: Request,
    name: str = Form(...),
    category: str = Form(...),
    price: str = Form(...),
    description: str = Form(""),
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """新增菜品。"""

    guard = ensure_manager(request, current_user)
    if guard is not None:
        return guard

    try:
        dish_name = clean_required_text(name, "菜品名称")
        dish_category = clean_required_text(category, "菜品类别")
        dish_price = parse_decimal(price, "菜品价格")
    except ValueError as exc:
        flash(request, str(exc), "danger")
        return redirect("/manager/catalog")

    if db.query(Dish).filter(Dish.name == dish_name).first():
        flash(request, "菜品名称已存在。", "danger")
        return redirect("/manager/catalog")

    db.add(
        Dish(
            name=dish_name,
            category=dish_category,
            price=dish_price,
            description=description.strip() or None,
        )
    )
    db.commit()
    flash(request, "菜品已新增。", "success")
    return redirect("/manager/catalog")


@router.post("/dishes/{dish_id}/toggle")
def toggle_dish(
    dish_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """启用/停用菜品。"""

    guard = ensure_manager(request, current_user)
    if guard is not None:
        return guard

    dish = db.get(Dish, dish_id)
    if dish is None:
        flash(request, "菜品不存在。", "danger")
        return redirect("/manager/catalog")

    dish.is_available = not dish.is_available
    db.commit()
    flash(request, "菜品状态已更新。", "success")
    return redirect("/manager/catalog")


@router.post("/condiments")
def create_condiment(
    request: Request,
    name: str = Form(...),
    extra_price: str = Form(...),
    description: str = Form(""),
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """新增调料。"""

    guard = ensure_manager(request, current_user)
    if guard is not None:
        return guard

    try:
        condiment_name = clean_required_text(name, "调料名称")
        condiment_price = parse_decimal(extra_price, "调料价格")
    except ValueError as exc:
        flash(request, str(exc), "danger")
        return redirect("/manager/catalog")

    if db.query(Condiment).filter(Condiment.name == condiment_name).first():
        flash(request, "调料名称已存在。", "danger")
        return redirect("/manager/catalog")

    db.add(
        Condiment(
            name=condiment_name,
            extra_price=condiment_price,
            description=description.strip() or None,
        )
    )
    db.commit()
    flash(request, "调料已新增。", "success")
    return redirect("/manager/catalog")


@router.post("/dishes/{dish_id}/condiments")
async def update_dish_condiments(
    dish_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """更新菜品可选调料集合。"""

    guard = ensure_manager(request, current_user)
    if guard is not None:
        return guard

    dish = db.query(Dish).options(selectinload(Dish.condiments)).filter(Dish.id == dish_id).first()
    if dish is None:
        flash(request, "菜品不存在。", "danger")
        return redirect("/manager/catalog")

    form = await request.form()
    condiment_ids = normalize_ids(form.getlist("condiment_ids"))
    condiments = db.query(Condiment).filter(Condiment.id.in_(condiment_ids)).all() if condiment_ids else []
    dish.condiments = condiments
    db.commit()
    flash(request, "菜品调料绑定已更新。", "success")
    return redirect("/manager/catalog")


@router.post("/drinks")
def create_drink(
    request: Request,
    name: str = Form(...),
    price: str = Form(...),
    description: str = Form(""),
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """新增饮料。"""

    guard = ensure_manager(request, current_user)
    if guard is not None:
        return guard

    try:
        drink_name = clean_required_text(name, "饮料名称")
        drink_price = parse_decimal(price, "饮料价格")
    except ValueError as exc:
        flash(request, str(exc), "danger")
        return redirect("/manager/catalog")

    if db.query(Drink).filter(Drink.name == drink_name).first():
        flash(request, "饮料名称已存在。", "danger")
        return redirect("/manager/catalog")

    db.add(
        Drink(
            name=drink_name,
            price=drink_price,
            description=description.strip() or None,
        )
    )
    db.commit()
    flash(request, "饮料已新增。", "success")
    return redirect("/manager/catalog")


@router.post("/drinks/{drink_id}/toggle")
def toggle_drink(
    drink_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """启用/停用饮料。"""

    guard = ensure_manager(request, current_user)
    if guard is not None:
        return guard

    drink = db.get(Drink, drink_id)
    if drink is None:
        flash(request, "饮料不存在。", "danger")
        return redirect("/manager/catalog")

    drink.is_available = not drink.is_available
    db.commit()
    flash(request, "饮料状态已更新。", "success")
    return redirect("/manager/catalog")


@router.post("/combos")
def create_combo(
    request: Request,
    name: str = Form(...),
    dish_count: int = Form(...),
    base_price: str = Form(...),
    description: str = Form(""),
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """新增套餐类型。"""

    guard = ensure_manager(request, current_user)
    if guard is not None:
        return guard

    try:
        combo_name = clean_required_text(name, "套餐名称")
        combo_base_price = parse_decimal(base_price, "套餐价格")
    except ValueError as exc:
        flash(request, str(exc), "danger")
        return redirect("/manager/catalog")

    if db.query(ComboType).filter(ComboType.name == combo_name).first():
        flash(request, "套餐名称已存在。", "danger")
        return redirect("/manager/catalog")

    db.add(
        ComboType(
            name=combo_name,
            dish_count=dish_count,
            base_price=combo_base_price,
            description=description.strip() or None,
        )
    )
    db.commit()
    flash(request, "套餐类型已新增。", "success")
    return redirect("/manager/catalog")


@router.post("/combos/{combo_id}/toggle")
def toggle_combo(
    combo_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """启用/停用套餐类型。"""

    guard = ensure_manager(request, current_user)
    if guard is not None:
        return guard

    combo = db.get(ComboType, combo_id)
    if combo is None:
        flash(request, "套餐不存在。", "danger")
        return redirect("/manager/catalog")

    combo.is_available = not combo.is_available
    db.commit()
    flash(request, "套餐状态已更新。", "success")
    return redirect("/manager/catalog")


@router.get("/orders")
def order_admin(
    request: Request,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """后台订单处理页。"""

    guard = ensure_manager(request, current_user)
    if guard is not None:
        return guard

    orders = (
        db.query(Order)
        .options(joinedload(Order.user), joinedload(Order.branch))
        .order_by(Order.created_at.desc())
        .all()
    )
    return render(
        request,
        "manager/orders.html",
        {
            "title": "订单处理",
            "orders": orders,
            "status_options": STATUS_OPTIONS,
        },
        current_user=current_user,
    )


@router.post("/orders/{order_id}/status")
def update_order_status(
    order_id: int,
    request: Request,
    status: str = Form(...),
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """按允许的状态流转规则更新订单状态。"""

    guard = ensure_manager(request, current_user)
    if guard is not None:
        return guard

    order = db.get(Order, order_id)
    if order is None:
        flash(request, "订单不存在。", "danger")
        return redirect("/manager/orders")

    allowed_statuses = ALLOWED_STATUS_TRANSITIONS.get(order.status, {order.status})
    if status not in allowed_statuses:
        flash(
            request,
            f"订单状态不允许从 {STATUS_LABELS.get(order.status, order.status)} 变更为 {STATUS_LABELS.get(status, status)}。",
            "danger",
        )
        return redirect("/manager/orders")

    order.status = status
    db.commit()
    flash(request, "订单状态已更新。", "success")
    return redirect("/manager/orders")


@router.get("/discounts")
def discounts_page(
    request: Request,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """折扣管理页。"""

    guard = ensure_manager(request, current_user)
    if guard is not None:
        return guard

    discounts = (
        db.query(DiscountRule)
        .options(joinedload(DiscountRule.approved_by))
        .order_by(DiscountRule.created_at.desc())
        .all()
    )
    return render(
        request,
        "manager/discounts.html",
        {
            "title": "折扣管理",
            "discounts": discounts,
            "dishes": db.query(Dish).order_by(Dish.id).all(),
            "drinks": db.query(Drink).order_by(Drink.id).all(),
            "combos": db.query(ComboType).order_by(ComboType.id).all(),
        },
        current_user=current_user,
    )


@router.post("/discounts")
def create_discount(
    request: Request,
    target_type: str = Form(...),
    target_id: int = Form(...),
    discount_rate: str = Form(...),
    start_date: str = Form(...),
    end_date: str = Form(...),
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """新增折扣规则。"""

    guard = ensure_manager(request, current_user)
    if guard is not None:
        return guard

    try:
        start = parse_date(start_date, "开始日期")
        end = parse_date(end_date, "结束日期")
        normalized_rate = parse_decimal(discount_rate, "折扣率")
    except ValueError as exc:
        flash(request, str(exc), "danger")
        return redirect("/manager/discounts")

    if end < start:
        flash(request, "折扣结束日期不能早于开始日期。", "danger")
        return redirect("/manager/discounts")

    target_model = {
        "dish": Dish,
        "drink": Drink,
        "combo": ComboType,
    }.get(target_type)
    if target_model is None or db.get(target_model, target_id) is None:
        flash(request, "折扣对象不存在。", "danger")
        return redirect("/manager/discounts")

    db.add(
        DiscountRule(
            target_type=target_type,
            target_id=target_id,
            discount_rate=normalized_rate,
            start_date=start,
            end_date=end,
            approved_by_id=current_user.id,
            is_active=True,
        )
    )
    db.commit()
    flash(request, "折扣规则已新增。", "success")
    return redirect("/manager/discounts")


@router.post("/discounts/{discount_id}/toggle")
def toggle_discount(
    discount_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """启用/停用折扣规则。"""

    guard = ensure_manager(request, current_user)
    if guard is not None:
        return guard

    discount = db.get(DiscountRule, discount_id)
    if discount is None:
        flash(request, "折扣规则不存在。", "danger")
        return redirect("/manager/discounts")

    discount.is_active = not discount.is_active
    db.commit()
    flash(request, "折扣状态已更新。", "success")
    return redirect("/manager/discounts")
