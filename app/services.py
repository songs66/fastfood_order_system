"""核心业务服务函数。

路由层负责接收请求与返回页面；
这个模块负责真正的业务计算，例如：
- 折扣计算；
- 购物车行项目构建；
- 订单落库；
- 首页/后台统计。
"""

from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from typing import Any

from fastapi import Request
from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload, selectinload

from app.models import (
    Branch,
    ComboType,
    Condiment,
    DailySoup,
    DiscountRule,
    Dish,
    Drink,
    Order,
    OrderCombo,
    OrderComboDish,
    OrderComboDishCondiment,
    OrderDish,
    OrderDishCondiment,
    OrderDrink,
)
from app.security import generate_order_no


MONEY = Decimal("0.01")


def as_decimal(value: Any) -> Decimal:
    """把金额统一规整到两位小数，避免金额字段在多次运算后出现精度漂移。"""

    return Decimal(str(value)).quantize(MONEY, rounding=ROUND_HALF_UP)


def parse_positive_int(value: Any, field_name: str) -> int:
    """把用户输入解析成正整数；不合法时抛出业务异常。"""

    try:
        number = int(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{field_name}必须是整数。") from exc

    if number <= 0:
        raise ValueError(f"{field_name}必须大于 0。")
    return number


def get_active_discount(db: Session, target_type: str, target_id: int) -> DiscountRule | None:
    """读取某个商品当前生效的最新折扣。

    这里使用 `== True` 而不是 `.is_(True)`，
    是为了兼容当前 SQL Server + pyodbc 组合生成的布尔 SQL。
    """

    today = date.today()
    return (
        db.query(DiscountRule)
        .filter(
            DiscountRule.target_type == target_type,
            DiscountRule.target_id == target_id,
            DiscountRule.is_active == True,
            DiscountRule.start_date <= today,
            DiscountRule.end_date >= today,
        )
        .order_by(DiscountRule.created_at.desc())
        .first()
    )


def apply_discount(base_price: Decimal, discount_rule: DiscountRule | None) -> tuple[Decimal, Decimal]:
    """返回折后单价与折扣率。"""

    base_price = as_decimal(base_price)
    if discount_rule is None:
        return base_price, Decimal("1.00")
    rate = Decimal(str(discount_rule.discount_rate))
    return (base_price * rate).quantize(MONEY, rounding=ROUND_HALF_UP), rate


def build_catalog_row(db: Session, target_type: str, target_id: int, price: Any, item: Any) -> dict[str, Any]:
    """把商品包装成模板易消费的目录行结构。"""

    discount_rule = get_active_discount(db, target_type, target_id)
    final_price, discount_rate = apply_discount(as_decimal(price), discount_rule)
    return {
        "item": item,
        "final_price": final_price,
        "discount_rate": discount_rate,
        "has_discount": discount_rate < Decimal("1.00"),
    }


def get_catalog_data(db: Session) -> dict[str, Any]:
    """读取顾客端菜单页所需的全部目录数据。"""

    branches = db.query(Branch).filter(Branch.is_active == True).order_by(Branch.id).all()
    soups = (
        db.query(DailySoup)
        .options(joinedload(DailySoup.branch))
        .filter(DailySoup.supply_date == date.today(), DailySoup.is_available == True)
        .order_by(DailySoup.branch_id)
        .all()
    )
    dishes = (
        db.query(Dish)
        .options(selectinload(Dish.condiments))
        .filter(Dish.is_available == True)
        .order_by(Dish.category, Dish.id)
        .all()
    )
    drinks = db.query(Drink).filter(Drink.is_available == True).order_by(Drink.id).all()
    combos = db.query(ComboType).filter(ComboType.is_available == True).order_by(ComboType.id).all()

    return {
        "branches": branches,
        "soups": soups,
        "dish_items": [build_catalog_row(db, "dish", dish.id, dish.price, dish) for dish in dishes],
        "drink_items": [build_catalog_row(db, "drink", drink.id, drink.price, drink) for drink in drinks],
        "combo_items": [build_catalog_row(db, "combo", combo.id, combo.base_price, combo) for combo in combos],
    }


def get_cart(request: Request) -> list[dict[str, Any]]:
    """读取当前 Session 购物车。"""

    return list(request.session.get("cart", []))


def save_cart(request: Request, cart: list[dict[str, Any]]) -> None:
    """把购物车重新写回 Session。"""

    request.session["cart"] = cart


def clear_cart(request: Request) -> None:
    """清空购物车。"""

    request.session["cart"] = []


def append_cart_item(request: Request, item: dict[str, Any]) -> None:
    """追加一个购物车行项目。"""

    cart = get_cart(request)
    cart.append(item)
    save_cart(request, cart)


def cart_total(cart: list[dict[str, Any]]) -> Decimal:
    """汇总购物车总金额。"""

    return sum((Decimal(item["line_total"]) for item in cart), start=Decimal("0.00")).quantize(MONEY)


def update_cart_quantities(request: Request, quantities: dict[str, int]) -> None:
    """根据表单回传数量刷新购物车。

    数量为 0 的行直接删除，相当于“更新 + 删除”合并操作。
    """

    cart = get_cart(request)
    updated: list[dict[str, Any]] = []
    for item in cart:
        quantity = quantities.get(item["row_id"], item["quantity"])
        if quantity > 0:
            item["quantity"] = quantity
            unit_total = Decimal(item["unit_total"])
            item["line_total"] = str(as_decimal(unit_total * quantity))
            updated.append(item)
    save_cart(request, updated)


def remove_cart_item(request: Request, row_id: str) -> None:
    """删除指定购物车行。"""

    save_cart(request, [item for item in get_cart(request) if item["row_id"] != row_id])


def resolve_condiments(db: Session, condiment_ids: list[int]) -> list[Condiment]:
    """把调料 ID 列表解析成实体列表。"""

    if not condiment_ids:
        return []
    return db.query(Condiment).filter(Condiment.id.in_(condiment_ids)).order_by(Condiment.id).all()


def build_dish_cart_item(db: Session, dish_id: int, quantity: int, condiment_ids: list[int]) -> dict[str, Any]:
    """构建单点菜品的购物车行。"""

    quantity = parse_positive_int(quantity, "菜品数量")
    dish = (
        db.query(Dish)
        .options(selectinload(Dish.condiments))
        .filter(Dish.id == dish_id, Dish.is_available == True)
        .first()
    )
    if dish is None:
        raise ValueError("菜品不存在或已下架。")

    allowed_ids = {item.id for item in dish.condiments}
    if any(condiment_id not in allowed_ids for condiment_id in condiment_ids):
        raise ValueError("存在不允许的调料选择。")

    condiments = resolve_condiments(db, condiment_ids)
    discounted_price, discount_rate = apply_discount(as_decimal(dish.price), get_active_discount(db, "dish", dish.id))
    extras_total = sum((as_decimal(item.extra_price) for item in condiments), start=Decimal("0.00"))
    unit_total = discounted_price + extras_total
    line_total = unit_total * quantity

    return {
        "row_id": generate_order_no(),
        "item_type": "dish",
        "item_id": dish.id,
        "name": dish.name,
        "quantity": quantity,
        "unit_price": str(as_decimal(dish.price)),
        "discount_rate": str(discount_rate),
        "unit_total": str(as_decimal(unit_total)),
        "line_total": str(as_decimal(line_total)),
        "description": "、".join(item.name for item in condiments) if condiments else "无调料",
        "condiments": [
            {"id": item.id, "name": item.name, "extra_price": str(as_decimal(item.extra_price))}
            for item in condiments
        ],
    }


def build_drink_cart_item(db: Session, drink_id: int, quantity: int) -> dict[str, Any]:
    """构建饮料购物车行。"""

    quantity = parse_positive_int(quantity, "饮料数量")
    drink = db.query(Drink).filter(Drink.id == drink_id, Drink.is_available == True).first()
    if drink is None:
        raise ValueError("饮料不存在或已下架。")

    discounted_price, discount_rate = apply_discount(as_decimal(drink.price), get_active_discount(db, "drink", drink.id))
    line_total = discounted_price * quantity

    return {
        "row_id": generate_order_no(),
        "item_type": "drink",
        "item_id": drink.id,
        "name": drink.name,
        "quantity": quantity,
        "unit_price": str(as_decimal(drink.price)),
        "discount_rate": str(discount_rate),
        "unit_total": str(as_decimal(discounted_price)),
        "line_total": str(as_decimal(line_total)),
        "description": drink.description or "饮料",
        "condiments": [],
    }


def build_combo_cart_item(
    db: Session,
    combo_type_id: int,
    quantity: int,
    selected_dish_ids: list[int],
    condiment_map: dict[int, list[int]],
) -> dict[str, Any]:
    """构建套餐购物车行。"""

    quantity = parse_positive_int(quantity, "套餐数量")
    combo = db.query(ComboType).filter(ComboType.id == combo_type_id, ComboType.is_available == True).first()
    if combo is None:
        raise ValueError("套餐类型不存在或已停用。")
    if len(selected_dish_ids) != combo.dish_count:
        raise ValueError(f"{combo.name} 需要选择 {combo.dish_count} 道菜。")
    if len(set(selected_dish_ids)) != len(selected_dish_ids):
        raise ValueError("套餐内菜品不能重复选择。")

    dishes = (
        db.query(Dish)
        .options(selectinload(Dish.condiments))
        .filter(Dish.id.in_(selected_dish_ids), Dish.is_available == True)
        .all()
    )
    if len(dishes) != combo.dish_count:
        raise ValueError("套餐内存在无效菜品。")

    dish_lookup = {dish.id: dish for dish in dishes}
    combo_dishes: list[dict[str, Any]] = []
    extras_total = Decimal("0.00")

    for dish_id in selected_dish_ids:
        dish = dish_lookup[dish_id]
        allowed_ids = {item.id for item in dish.condiments}
        selected_condiment_ids = condiment_map.get(dish_id, [])
        if any(condiment_id not in allowed_ids for condiment_id in selected_condiment_ids):
            raise ValueError(f"{dish.name} 的调料选择无效。")
        condiments = resolve_condiments(db, selected_condiment_ids)
        extras_total += sum((as_decimal(item.extra_price) for item in condiments), start=Decimal("0.00"))
        combo_dishes.append(
            {
                "id": dish.id,
                "name": dish.name,
                "condiments": [
                    {"id": item.id, "name": item.name, "extra_price": str(as_decimal(item.extra_price))}
                    for item in condiments
                ],
            }
        )

    discounted_price, discount_rate = apply_discount(
        as_decimal(combo.base_price),
        get_active_discount(db, "combo", combo.id),
    )
    unit_total = discounted_price + extras_total
    line_total = unit_total * quantity

    return {
        "row_id": generate_order_no(),
        "item_type": "combo",
        "item_id": combo.id,
        "name": combo.name,
        "quantity": quantity,
        "unit_price": str(as_decimal(combo.base_price)),
        "discount_rate": str(discount_rate),
        "unit_total": str(as_decimal(unit_total)),
        "line_total": str(as_decimal(line_total)),
        "description": "、".join(dish["name"] for dish in combo_dishes),
        "combo_dishes": combo_dishes,
        "dish_count": combo.dish_count,
    }


def get_branch_soup_name(db: Session, branch_id: int) -> str | None:
    """读取某个分店当天供应的汤品名称。"""

    soup = (
        db.query(DailySoup)
        .filter(
            DailySoup.branch_id == branch_id,
            DailySoup.supply_date == date.today(),
            DailySoup.is_available == True,
        )
        .order_by(DailySoup.id.desc())
        .first()
    )
    return soup.soup_name if soup else None


def create_order_from_cart(
    db: Session,
    user_id: int,
    branch_id: int,
    remark: str | None,
    cart: list[dict[str, Any]],
) -> Order:
    """将购物车内容落库为正式订单。"""

    if not cart:
        raise ValueError("购物车为空，无法提交订单。")

    branch = db.get(Branch, branch_id)
    if branch is None or not branch.is_active:
        raise ValueError("所选分店不存在或已停用。")

    order = Order(
        order_no=generate_order_no(),
        user_id=user_id,
        branch_id=branch_id,
        remark=(remark or "").strip() or None,
        status="pending",
        total_amount=Decimal("0.00"),
    )
    db.add(order)
    db.flush()

    total_amount = Decimal("0.00")
    soup_name = get_branch_soup_name(db, branch_id)

    for item in cart:
        quantity = parse_positive_int(item["quantity"], "订单商品数量")
        unit_price = Decimal(item["unit_price"])
        discount_rate = Decimal(item["discount_rate"])
        final_price = Decimal(item["line_total"])
        total_amount += final_price

        if item["item_type"] == "dish":
            order_dish = OrderDish(
                order_id=order.id,
                dish_id=item["item_id"],
                quantity=quantity,
                unit_price=unit_price,
                discount_rate=discount_rate,
                final_price=final_price,
            )
            db.add(order_dish)
            db.flush()
            for condiment in item.get("condiments", []):
                db.add(OrderDishCondiment(order_dish_id=order_dish.id, condiment_id=condiment["id"]))

        elif item["item_type"] == "drink":
            db.add(
                OrderDrink(
                    order_id=order.id,
                    drink_id=item["item_id"],
                    quantity=quantity,
                    unit_price=unit_price,
                    discount_rate=discount_rate,
                    final_price=final_price,
                )
            )

        elif item["item_type"] == "combo":
            order_combo = OrderCombo(
                order_id=order.id,
                combo_type_id=item["item_id"],
                quantity=quantity,
                unit_price=unit_price,
                discount_rate=discount_rate,
                final_price=final_price,
                rice_included=True,
                soup_name=soup_name,
            )
            db.add(order_combo)
            db.flush()
            for combo_dish in item.get("combo_dishes", []):
                combo_row = OrderComboDish(order_combo_id=order_combo.id, dish_id=combo_dish["id"])
                db.add(combo_row)
                db.flush()
                for condiment in combo_dish.get("condiments", []):
                    db.add(
                        OrderComboDishCondiment(
                            order_combo_dish_id=combo_row.id,
                            condiment_id=condiment["id"],
                        )
                    )
        else:
            raise ValueError("购物车中存在无法识别的商品类型。")

    order.total_amount = as_decimal(total_amount)
    db.commit()
    db.refresh(order)
    return order


def get_sales_summary(db: Session) -> dict[str, Any]:
    """汇总后台首页展示的订单统计。"""

    total_orders = db.query(func.count(Order.id)).scalar() or 0
    total_sales = db.query(func.coalesce(func.sum(Order.total_amount), 0)).scalar() or 0
    completed_orders = db.query(func.count(Order.id)).filter(Order.status == "completed").scalar() or 0
    pending_orders = (
        db.query(func.count(Order.id))
        .filter(Order.status.in_(["pending", "preparing", "delivering"]))
        .scalar()
        or 0
    )
    return {
        "total_orders": total_orders,
        "total_sales": as_decimal(total_sales),
        "completed_orders": completed_orders,
        "pending_orders": pending_orders,
    }
