/*
    01_schema.sql
    -------------
    作用：
    1. 清理旧表，便于反复重建；
    2. 按课程设计实体关系创建业务表；
    3. 补充主键、外键、检查约束与常用索引。
*/

USE FastFoodOrderDB;
GO

/* 先按依赖顺序删除旧表，避免外键阻塞重建。 */
IF OBJECT_ID(N'dbo.order_combo_dish_condiments', N'U') IS NOT NULL DROP TABLE dbo.order_combo_dish_condiments;
IF OBJECT_ID(N'dbo.order_combo_dishes', N'U') IS NOT NULL DROP TABLE dbo.order_combo_dishes;
IF OBJECT_ID(N'dbo.order_combos', N'U') IS NOT NULL DROP TABLE dbo.order_combos;
IF OBJECT_ID(N'dbo.order_drinks', N'U') IS NOT NULL DROP TABLE dbo.order_drinks;
IF OBJECT_ID(N'dbo.order_dish_condiments', N'U') IS NOT NULL DROP TABLE dbo.order_dish_condiments;
IF OBJECT_ID(N'dbo.order_dishes', N'U') IS NOT NULL DROP TABLE dbo.order_dishes;
IF OBJECT_ID(N'dbo.orders', N'U') IS NOT NULL DROP TABLE dbo.orders;
IF OBJECT_ID(N'dbo.discount_rules', N'U') IS NOT NULL DROP TABLE dbo.discount_rules;
IF OBJECT_ID(N'dbo.daily_soups', N'U') IS NOT NULL DROP TABLE dbo.daily_soups;
IF OBJECT_ID(N'dbo.combo_types', N'U') IS NOT NULL DROP TABLE dbo.combo_types;
IF OBJECT_ID(N'dbo.dish_condiments', N'U') IS NOT NULL DROP TABLE dbo.dish_condiments;
IF OBJECT_ID(N'dbo.condiments', N'U') IS NOT NULL DROP TABLE dbo.condiments;
IF OBJECT_ID(N'dbo.drinks', N'U') IS NOT NULL DROP TABLE dbo.drinks;
IF OBJECT_ID(N'dbo.dishes', N'U') IS NOT NULL DROP TABLE dbo.dishes;
IF OBJECT_ID(N'dbo.branches', N'U') IS NOT NULL DROP TABLE dbo.branches;
IF OBJECT_ID(N'dbo.users', N'U') IS NOT NULL DROP TABLE dbo.users;
GO

/* 用户表：保存顾客与经理账号。 */
CREATE TABLE dbo.users (
    id INT IDENTITY(1,1) PRIMARY KEY,
    username VARCHAR(50) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    full_name NVARCHAR(50) NOT NULL,
    phone VARCHAR(20) NULL,
    address NVARCHAR(255) NULL,
    role VARCHAR(20) NOT NULL CONSTRAINT ck_users_role CHECK (role IN ('customer', 'manager')),
    is_active BIT NOT NULL DEFAULT 1,
    created_at DATETIME2 NOT NULL DEFAULT SYSDATETIME()
);
GO

/* 分店表：维护门店及配送地址。 */
CREATE TABLE dbo.branches (
    id INT IDENTITY(1,1) PRIMARY KEY,
    name NVARCHAR(100) NOT NULL UNIQUE,
    address NVARCHAR(255) NOT NULL,
    phone VARCHAR(20) NULL,
    is_active BIT NOT NULL DEFAULT 1
);
GO

/* 菜品表：保存可单点菜品。 */
CREATE TABLE dbo.dishes (
    id INT IDENTITY(1,1) PRIMARY KEY,
    name NVARCHAR(100) NOT NULL UNIQUE,
    category NVARCHAR(50) NOT NULL DEFAULT N'家常菜',
    price DECIMAL(10,2) NOT NULL CONSTRAINT ck_dishes_price CHECK (price >= 0),
    description NVARCHAR(MAX) NULL,
    is_available BIT NOT NULL DEFAULT 1
);
GO

/* 饮料表。 */
CREATE TABLE dbo.drinks (
    id INT IDENTITY(1,1) PRIMARY KEY,
    name NVARCHAR(100) NOT NULL UNIQUE,
    price DECIMAL(10,2) NOT NULL CONSTRAINT ck_drinks_price CHECK (price >= 0),
    description NVARCHAR(MAX) NULL,
    is_available BIT NOT NULL DEFAULT 1
);
GO

/* 调料表：支持额外价格。 */
CREATE TABLE dbo.condiments (
    id INT IDENTITY(1,1) PRIMARY KEY,
    name NVARCHAR(100) NOT NULL UNIQUE,
    description NVARCHAR(MAX) NULL,
    extra_price DECIMAL(10,2) NOT NULL DEFAULT 0 CONSTRAINT ck_condiments_extra_price CHECK (extra_price >= 0)
);
GO

/* 菜品-调料关联表：约束“哪些调料可以搭配哪些菜”。 */
CREATE TABLE dbo.dish_condiments (
    dish_id INT NOT NULL,
    condiment_id INT NOT NULL,
    CONSTRAINT pk_dish_condiments PRIMARY KEY (dish_id, condiment_id),
    CONSTRAINT fk_dish_condiments_dish FOREIGN KEY (dish_id) REFERENCES dbo.dishes(id) ON DELETE CASCADE,
    CONSTRAINT fk_dish_condiments_condiment FOREIGN KEY (condiment_id) REFERENCES dbo.condiments(id) ON DELETE CASCADE
);
GO

/* 套餐类型表：课程设计中只允许两菜套餐与三菜套餐。 */
CREATE TABLE dbo.combo_types (
    id INT IDENTITY(1,1) PRIMARY KEY,
    name NVARCHAR(100) NOT NULL UNIQUE,
    dish_count INT NOT NULL CONSTRAINT ck_combo_types_dish_count CHECK (dish_count IN (2, 3)),
    base_price DECIMAL(10,2) NOT NULL CONSTRAINT ck_combo_types_base_price CHECK (base_price >= 0),
    description NVARCHAR(MAX) NULL,
    is_available BIT NOT NULL DEFAULT 1
);
GO

/* 每日汤品表：同一分店同一天只允许维护一条记录。 */
CREATE TABLE dbo.daily_soups (
    id INT IDENTITY(1,1) PRIMARY KEY,
    branch_id INT NOT NULL,
    soup_name NVARCHAR(100) NOT NULL,
    supply_date DATE NOT NULL,
    is_available BIT NOT NULL DEFAULT 1,
    CONSTRAINT uq_daily_soups_branch_date UNIQUE (branch_id, supply_date),
    CONSTRAINT fk_daily_soups_branch FOREIGN KEY (branch_id) REFERENCES dbo.branches(id) ON DELETE CASCADE
);
GO

/* 折扣规则表：用 target_type + target_id 表示折扣目标。 */
CREATE TABLE dbo.discount_rules (
    id INT IDENTITY(1,1) PRIMARY KEY,
    target_type VARCHAR(20) NOT NULL CONSTRAINT ck_discount_rules_target_type CHECK (target_type IN ('dish', 'drink', 'combo')),
    target_id INT NOT NULL,
    discount_rate DECIMAL(4,2) NOT NULL CONSTRAINT ck_discount_rules_rate CHECK (discount_rate > 0 AND discount_rate <= 1),
    start_date DATE NOT NULL,
    end_date DATE NOT NULL,
    approved_by_id INT NOT NULL,
    is_active BIT NOT NULL DEFAULT 1,
    created_at DATETIME2 NOT NULL DEFAULT SYSDATETIME(),
    CONSTRAINT fk_discount_rules_user FOREIGN KEY (approved_by_id) REFERENCES dbo.users(id)
);
GO

/* 订单主表。 */
CREATE TABLE dbo.orders (
    id INT IDENTITY(1,1) PRIMARY KEY,
    order_no VARCHAR(50) NOT NULL UNIQUE,
    user_id INT NOT NULL,
    branch_id INT NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'pending'
        CONSTRAINT ck_orders_status CHECK (status IN ('pending', 'preparing', 'delivering', 'completed', 'cancelled')),
    total_amount DECIMAL(10,2) NOT NULL DEFAULT 0 CONSTRAINT ck_orders_total_amount CHECK (total_amount >= 0),
    remark NVARCHAR(MAX) NULL,
    created_at DATETIME2 NOT NULL DEFAULT SYSDATETIME(),
    updated_at DATETIME2 NOT NULL DEFAULT SYSDATETIME(),
    CONSTRAINT fk_orders_user FOREIGN KEY (user_id) REFERENCES dbo.users(id),
    CONSTRAINT fk_orders_branch FOREIGN KEY (branch_id) REFERENCES dbo.branches(id)
);
GO

/* 订单单点菜品明细。 */
CREATE TABLE dbo.order_dishes (
    id INT IDENTITY(1,1) PRIMARY KEY,
    order_id INT NOT NULL,
    dish_id INT NOT NULL,
    quantity INT NOT NULL CONSTRAINT ck_order_dishes_quantity CHECK (quantity > 0),
    unit_price DECIMAL(10,2) NOT NULL,
    discount_rate DECIMAL(4,2) NOT NULL DEFAULT 1,
    final_price DECIMAL(10,2) NOT NULL CONSTRAINT ck_order_dishes_final_price CHECK (final_price >= 0),
    CONSTRAINT fk_order_dishes_order FOREIGN KEY (order_id) REFERENCES dbo.orders(id) ON DELETE CASCADE,
    CONSTRAINT fk_order_dishes_dish FOREIGN KEY (dish_id) REFERENCES dbo.dishes(id)
);
GO

/* 订单单点菜品-调料关联。 */
CREATE TABLE dbo.order_dish_condiments (
    id INT IDENTITY(1,1) PRIMARY KEY,
    order_dish_id INT NOT NULL,
    condiment_id INT NOT NULL,
    CONSTRAINT fk_order_dish_condiments_order_dish FOREIGN KEY (order_dish_id) REFERENCES dbo.order_dishes(id) ON DELETE CASCADE,
    CONSTRAINT fk_order_dish_condiments_condiment FOREIGN KEY (condiment_id) REFERENCES dbo.condiments(id)
);
GO

/* 订单饮料明细。 */
CREATE TABLE dbo.order_drinks (
    id INT IDENTITY(1,1) PRIMARY KEY,
    order_id INT NOT NULL,
    drink_id INT NOT NULL,
    quantity INT NOT NULL CONSTRAINT ck_order_drinks_quantity CHECK (quantity > 0),
    unit_price DECIMAL(10,2) NOT NULL,
    discount_rate DECIMAL(4,2) NOT NULL DEFAULT 1,
    final_price DECIMAL(10,2) NOT NULL CONSTRAINT ck_order_drinks_final_price CHECK (final_price >= 0),
    CONSTRAINT fk_order_drinks_order FOREIGN KEY (order_id) REFERENCES dbo.orders(id) ON DELETE CASCADE,
    CONSTRAINT fk_order_drinks_drink FOREIGN KEY (drink_id) REFERENCES dbo.drinks(id)
);
GO

/* 订单套餐明细。 */
CREATE TABLE dbo.order_combos (
    id INT IDENTITY(1,1) PRIMARY KEY,
    order_id INT NOT NULL,
    combo_type_id INT NOT NULL,
    quantity INT NOT NULL CONSTRAINT ck_order_combos_quantity CHECK (quantity > 0),
    unit_price DECIMAL(10,2) NOT NULL,
    discount_rate DECIMAL(4,2) NOT NULL DEFAULT 1,
    final_price DECIMAL(10,2) NOT NULL CONSTRAINT ck_order_combos_final_price CHECK (final_price >= 0),
    rice_included BIT NOT NULL DEFAULT 1,
    soup_name NVARCHAR(100) NULL,
    CONSTRAINT fk_order_combos_order FOREIGN KEY (order_id) REFERENCES dbo.orders(id) ON DELETE CASCADE,
    CONSTRAINT fk_order_combos_combo FOREIGN KEY (combo_type_id) REFERENCES dbo.combo_types(id)
);
GO

/* 套餐内具体菜品。 */
CREATE TABLE dbo.order_combo_dishes (
    id INT IDENTITY(1,1) PRIMARY KEY,
    order_combo_id INT NOT NULL,
    dish_id INT NOT NULL,
    CONSTRAINT fk_order_combo_dishes_combo FOREIGN KEY (order_combo_id) REFERENCES dbo.order_combos(id) ON DELETE CASCADE,
    CONSTRAINT fk_order_combo_dishes_dish FOREIGN KEY (dish_id) REFERENCES dbo.dishes(id)
);
GO

/* 套餐内具体菜品-调料关联。 */
CREATE TABLE dbo.order_combo_dish_condiments (
    id INT IDENTITY(1,1) PRIMARY KEY,
    order_combo_dish_id INT NOT NULL,
    condiment_id INT NOT NULL,
    CONSTRAINT fk_order_combo_dish_condiments_combo_dish FOREIGN KEY (order_combo_dish_id) REFERENCES dbo.order_combo_dishes(id) ON DELETE CASCADE,
    CONSTRAINT fk_order_combo_dish_condiments_condiment FOREIGN KEY (condiment_id) REFERENCES dbo.condiments(id)
);
GO

/* 常用查询索引：按用户名、订单时间、订单状态等字段加速查询。 */
CREATE INDEX ix_users_username ON dbo.users(username);
CREATE INDEX ix_orders_user_id ON dbo.orders(user_id);
CREATE INDEX ix_orders_branch_id ON dbo.orders(branch_id);
CREATE INDEX ix_orders_status ON dbo.orders(status);
CREATE INDEX ix_orders_created_at ON dbo.orders(created_at);
CREATE INDEX ix_dishes_name ON dbo.dishes(name);
GO
