"""项目所有 ORM 模型。

模型层直接映射课程设计里的主要实体：
- 用户、分店、菜品、饮料、调料、套餐；
- 每日汤品、折扣规则；
- 订单及其明细。
"""

from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Table,
    UniqueConstraint,
    Unicode,
    UnicodeText,
)
from sqlalchemy.orm import relationship

from app.database import Base


# 菜品与调料是多对多关系，用中间表表达“哪些调料可用于哪道菜”。
dish_condiments = Table(
    "dish_condiments",
    Base.metadata,
    Column("dish_id", Integer, ForeignKey("dishes.id", ondelete="CASCADE"), primary_key=True),
    Column("condiment_id", Integer, ForeignKey("condiments.id", ondelete="CASCADE"), primary_key=True),
)


class User(Base):
    """系统用户：既包含顾客，也包含经理账号。"""

    __tablename__ = "users"

    id = Column(Integer, primary_key=True, autoincrement=True)
    username = Column(String(50), nullable=False, unique=True, index=True)
    password_hash = Column(String(255), nullable=False)
    full_name = Column(Unicode(50), nullable=False)
    phone = Column(String(20), nullable=True)
    address = Column(Unicode(255), nullable=True)
    role = Column(String(20), nullable=False, default="customer")
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)

    orders = relationship("Order", back_populates="user")
    approved_discounts = relationship("DiscountRule", back_populates="approved_by")

    __table_args__ = (
        CheckConstraint("role IN ('customer', 'manager')", name="ck_users_role"),
    )


class Branch(Base):
    """快餐门店/配送分店。"""

    __tablename__ = "branches"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(Unicode(100), nullable=False, unique=True)
    address = Column(Unicode(255), nullable=False)
    phone = Column(String(20), nullable=True)
    is_active = Column(Boolean, nullable=False, default=True)

    orders = relationship("Order", back_populates="branch")
    daily_soups = relationship("DailySoup", back_populates="branch", cascade="all, delete-orphan")


class Dish(Base):
    """可单点菜品。"""

    __tablename__ = "dishes"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(Unicode(100), nullable=False, unique=True, index=True)
    category = Column(Unicode(50), nullable=False, default="家常菜")
    price = Column(Numeric(10, 2), nullable=False)
    description = Column(UnicodeText, nullable=True)
    is_available = Column(Boolean, nullable=False, default=True)

    condiments = relationship("Condiment", secondary=dish_condiments, back_populates="dishes")
    order_dishes = relationship("OrderDish", back_populates="dish")
    order_combo_dishes = relationship("OrderComboDish", back_populates="dish")

    __table_args__ = (
        CheckConstraint("price >= 0", name="ck_dishes_price"),
    )


class Drink(Base):
    """饮料。"""

    __tablename__ = "drinks"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(Unicode(100), nullable=False, unique=True)
    price = Column(Numeric(10, 2), nullable=False)
    description = Column(UnicodeText, nullable=True)
    is_available = Column(Boolean, nullable=False, default=True)

    order_drinks = relationship("OrderDrink", back_populates="drink")

    __table_args__ = (
        CheckConstraint("price >= 0", name="ck_drinks_price"),
    )


class Condiment(Base):
    """菜品附加调料。"""

    __tablename__ = "condiments"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(Unicode(100), nullable=False, unique=True)
    description = Column(UnicodeText, nullable=True)
    extra_price = Column(Numeric(10, 2), nullable=False, default=0)

    dishes = relationship("Dish", secondary=dish_condiments, back_populates="condiments")
    order_dish_condiments = relationship("OrderDishCondiment", back_populates="condiment")
    order_combo_dish_condiments = relationship("OrderComboDishCondiment", back_populates="condiment")

    __table_args__ = (
        CheckConstraint("extra_price >= 0", name="ck_condiments_extra_price"),
    )


class ComboType(Base):
    """套餐类型，按两菜/三菜区分。"""

    __tablename__ = "combo_types"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(Unicode(100), nullable=False, unique=True)
    dish_count = Column(Integer, nullable=False)
    base_price = Column(Numeric(10, 2), nullable=False)
    description = Column(UnicodeText, nullable=True)
    is_available = Column(Boolean, nullable=False, default=True)

    order_combos = relationship("OrderCombo", back_populates="combo_type")

    __table_args__ = (
        CheckConstraint("dish_count IN (2, 3)", name="ck_combo_types_dish_count"),
        CheckConstraint("base_price >= 0", name="ck_combo_types_base_price"),
    )


class DailySoup(Base):
    """分店某一天供应的汤品。"""

    __tablename__ = "daily_soups"

    id = Column(Integer, primary_key=True, autoincrement=True)
    branch_id = Column(Integer, ForeignKey("branches.id", ondelete="CASCADE"), nullable=False)
    soup_name = Column(Unicode(100), nullable=False)
    supply_date = Column(Date, nullable=False)
    is_available = Column(Boolean, nullable=False, default=True)

    branch = relationship("Branch", back_populates="daily_soups")

    __table_args__ = (
        UniqueConstraint("branch_id", "supply_date", name="uq_daily_soups_branch_date"),
    )


class DiscountRule(Base):
    """折扣规则。

    target_type + target_id 形成一个“多态目标”：
    - dish: 菜品
    - drink: 饮料
    - combo: 套餐
    """

    __tablename__ = "discount_rules"

    id = Column(Integer, primary_key=True, autoincrement=True)
    target_type = Column(String(20), nullable=False)
    target_id = Column(Integer, nullable=False)
    discount_rate = Column(Numeric(4, 2), nullable=False)
    start_date = Column(Date, nullable=False)
    end_date = Column(Date, nullable=False)
    approved_by_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)

    approved_by = relationship("User", back_populates="approved_discounts")

    __table_args__ = (
        CheckConstraint("target_type IN ('dish', 'drink', 'combo')", name="ck_discount_rules_target_type"),
        CheckConstraint("discount_rate > 0 AND discount_rate <= 1", name="ck_discount_rules_rate"),
    )


class Order(Base):
    """订单主表。"""

    __tablename__ = "orders"

    id = Column(Integer, primary_key=True, autoincrement=True)
    order_no = Column(String(50), nullable=False, unique=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    branch_id = Column(Integer, ForeignKey("branches.id"), nullable=False, index=True)
    status = Column(String(20), nullable=False, default="pending", index=True)
    total_amount = Column(Numeric(10, 2), nullable=False, default=0)
    remark = Column(UnicodeText, nullable=True)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow, index=True)
    updated_at = Column(DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    user = relationship("User", back_populates="orders")
    branch = relationship("Branch", back_populates="orders")
    order_dishes = relationship("OrderDish", back_populates="order", cascade="all, delete-orphan")
    order_drinks = relationship("OrderDrink", back_populates="order", cascade="all, delete-orphan")
    order_combos = relationship("OrderCombo", back_populates="order", cascade="all, delete-orphan")

    __table_args__ = (
        CheckConstraint(
            "status IN ('pending', 'preparing', 'delivering', 'completed', 'cancelled')",
            name="ck_orders_status",
        ),
        CheckConstraint("total_amount >= 0", name="ck_orders_total_amount"),
    )


class OrderDish(Base):
    """订单中的单点菜品明细。"""

    __tablename__ = "order_dishes"

    id = Column(Integer, primary_key=True, autoincrement=True)
    order_id = Column(Integer, ForeignKey("orders.id", ondelete="CASCADE"), nullable=False)
    dish_id = Column(Integer, ForeignKey("dishes.id"), nullable=False)
    quantity = Column(Integer, nullable=False, default=1)
    unit_price = Column(Numeric(10, 2), nullable=False)
    discount_rate = Column(Numeric(4, 2), nullable=False, default=1)
    final_price = Column(Numeric(10, 2), nullable=False)

    order = relationship("Order", back_populates="order_dishes")
    dish = relationship("Dish", back_populates="order_dishes")
    condiments = relationship("OrderDishCondiment", back_populates="order_dish", cascade="all, delete-orphan")

    __table_args__ = (
        CheckConstraint("quantity > 0", name="ck_order_dishes_quantity"),
        CheckConstraint("final_price >= 0", name="ck_order_dishes_final_price"),
    )


class OrderDishCondiment(Base):
    """订单单点菜品与调料的关联表。"""

    __tablename__ = "order_dish_condiments"

    id = Column(Integer, primary_key=True, autoincrement=True)
    order_dish_id = Column(Integer, ForeignKey("order_dishes.id", ondelete="CASCADE"), nullable=False)
    condiment_id = Column(Integer, ForeignKey("condiments.id"), nullable=False)

    order_dish = relationship("OrderDish", back_populates="condiments")
    condiment = relationship("Condiment", back_populates="order_dish_condiments")


class OrderDrink(Base):
    """订单中的饮料明细。"""

    __tablename__ = "order_drinks"

    id = Column(Integer, primary_key=True, autoincrement=True)
    order_id = Column(Integer, ForeignKey("orders.id", ondelete="CASCADE"), nullable=False)
    drink_id = Column(Integer, ForeignKey("drinks.id"), nullable=False)
    quantity = Column(Integer, nullable=False, default=1)
    unit_price = Column(Numeric(10, 2), nullable=False)
    discount_rate = Column(Numeric(4, 2), nullable=False, default=1)
    final_price = Column(Numeric(10, 2), nullable=False)

    order = relationship("Order", back_populates="order_drinks")
    drink = relationship("Drink", back_populates="order_drinks")

    __table_args__ = (
        CheckConstraint("quantity > 0", name="ck_order_drinks_quantity"),
        CheckConstraint("final_price >= 0", name="ck_order_drinks_final_price"),
    )


class OrderCombo(Base):
    """订单中的套餐明细。"""

    __tablename__ = "order_combos"

    id = Column(Integer, primary_key=True, autoincrement=True)
    order_id = Column(Integer, ForeignKey("orders.id", ondelete="CASCADE"), nullable=False)
    combo_type_id = Column(Integer, ForeignKey("combo_types.id"), nullable=False)
    quantity = Column(Integer, nullable=False, default=1)
    unit_price = Column(Numeric(10, 2), nullable=False)
    discount_rate = Column(Numeric(4, 2), nullable=False, default=1)
    final_price = Column(Numeric(10, 2), nullable=False)
    rice_included = Column(Boolean, nullable=False, default=True)
    soup_name = Column(Unicode(100), nullable=True)

    order = relationship("Order", back_populates="order_combos")
    combo_type = relationship("ComboType", back_populates="order_combos")
    combo_dishes = relationship("OrderComboDish", back_populates="order_combo", cascade="all, delete-orphan")

    __table_args__ = (
        CheckConstraint("quantity > 0", name="ck_order_combos_quantity"),
        CheckConstraint("final_price >= 0", name="ck_order_combos_final_price"),
    )


class OrderComboDish(Base):
    """套餐中被选中的具体菜品。"""

    __tablename__ = "order_combo_dishes"

    id = Column(Integer, primary_key=True, autoincrement=True)
    order_combo_id = Column(Integer, ForeignKey("order_combos.id", ondelete="CASCADE"), nullable=False)
    dish_id = Column(Integer, ForeignKey("dishes.id"), nullable=False)

    order_combo = relationship("OrderCombo", back_populates="combo_dishes")
    dish = relationship("Dish", back_populates="order_combo_dishes")
    condiments = relationship(
        "OrderComboDishCondiment",
        back_populates="order_combo_dish",
        cascade="all, delete-orphan",
    )


class OrderComboDishCondiment(Base):
    """套餐内具体菜品的调料关联表。"""

    __tablename__ = "order_combo_dish_condiments"

    id = Column(Integer, primary_key=True, autoincrement=True)
    order_combo_dish_id = Column(Integer, ForeignKey("order_combo_dishes.id", ondelete="CASCADE"), nullable=False)
    condiment_id = Column(Integer, ForeignKey("condiments.id"), nullable=False)

    order_combo_dish = relationship("OrderComboDish", back_populates="condiments")
    condiment = relationship("Condiment", back_populates="order_combo_dish_condiments")
