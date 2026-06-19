/*
    02_seed_data.sql
    ----------------
    作用：
    1. 清空演示数据；
    2. 写入课程设计展示所需的基础测试数据；
    3. 与 Python 初始化脚本保持同一业务口径。
*/

USE FastFoodOrderDB;
GO

/* 先清空明细表，再清空主表，保证重复执行脚本时不会违反外键约束。 */
DELETE FROM dbo.order_combo_dish_condiments;
DELETE FROM dbo.order_combo_dishes;
DELETE FROM dbo.order_combos;
DELETE FROM dbo.order_drinks;
DELETE FROM dbo.order_dish_condiments;
DELETE FROM dbo.order_dishes;
DELETE FROM dbo.orders;
DELETE FROM dbo.discount_rules;
DELETE FROM dbo.daily_soups;
DELETE FROM dbo.dish_condiments;
DELETE FROM dbo.combo_types;
DELETE FROM dbo.condiments;
DELETE FROM dbo.drinks;
DELETE FROM dbo.dishes;
DELETE FROM dbo.branches;
DELETE FROM dbo.users;
GO

/* 固定插入两个基础账号：经理与顾客。 */
SET IDENTITY_INSERT dbo.users ON;
INSERT INTO dbo.users (id, username, password_hash, full_name, phone, address, role, is_active, created_at)
VALUES
(1, 'admin', '$2b$12$QOzK4UkJ4dt3hoSwRCh0D.9Qke/tY.cFu9w9qMGKRyeiwyRn2BosK', N'系统经理', '13800000000', N'总店办公室', 'manager', 1, SYSDATETIME()),
(2, 'zhangsan', '$2b$12$QOzK4UkJ4dt3hoSwRCh0D.9Qke/tY.cFu9w9qMGKRyeiwyRn2BosK', N'张三', '13900000000', N'学生公寓 8 号楼 302', 'customer', 1, SYSDATETIME());
SET IDENTITY_INSERT dbo.users OFF;
GO

/* 两个配送分店。 */
INSERT INTO dbo.branches (name, address, phone, is_active)
VALUES
(N'中心校区店', N'济南大学中心校区东门', '0531-88880001', 1),
(N'西校区店', N'济南大学西校区商业街', '0531-88880002', 1);
GO

/* 调料数据。 */
INSERT INTO dbo.condiments (name, description, extra_price)
VALUES
(N'微辣', N'轻微辣度，适合大多数顾客。', 0.00),
(N'特辣', N'重辣口味。', 0.50),
(N'蒜香', N'增加蒜香风味。', 0.50),
(N'香菜', N'增加香菜点缀。', 0.00),
(N'酱香', N'增加酱香口味。', 0.50);
GO

/* 菜品数据。 */
INSERT INTO dbo.dishes (name, category, price, description, is_available)
VALUES
(N'宫保鸡丁', N'荤菜', 18.00, N'经典川味菜品，鸡肉鲜嫩，口感微辣。', 1),
(N'鱼香肉丝', N'荤菜', 16.00, N'酸甜微辣，适合搭配米饭。', 1),
(N'红烧茄子', N'素菜', 12.00, N'软糯入味，家常素菜。', 1),
(N'土豆牛腩', N'荤菜', 22.00, N'牛腩软烂，土豆绵密。', 1),
(N'番茄炒蛋', N'素菜', 10.00, N'酸甜开胃，经典家常菜。', 1),
(N'香辣鸡腿', N'荤菜', 15.00, N'外香里嫩，香辣可口。', 1);
GO

/* 绑定每道菜允许选择的调料。 */
INSERT INTO dbo.dish_condiments (dish_id, condiment_id)
VALUES
(1,1),(1,2),(1,3),
(2,1),(2,2),(2,4),
(3,3),(3,5),
(4,1),(4,5),
(5,4),
(6,1),(6,2),(6,3);
GO

/* 饮料数据。 */
INSERT INTO dbo.drinks (name, price, description, is_available)
VALUES
(N'可乐', 5.00, N'冰镇碳酸饮料。', 1),
(N'橙汁', 6.00, N'果味饮料。', 1),
(N'矿泉水', 3.00, N'瓶装饮用水。', 1),
(N'奶茶', 10.00, N'热销甜饮。', 1);
GO

/* 两种套餐类型。 */
INSERT INTO dbo.combo_types (name, dish_count, base_price, description, is_available)
VALUES
(N'两菜套餐', 2, 28.00, N'任选两道菜，包含米饭和当日汤品。', 1),
(N'三菜套餐', 3, 38.00, N'任选三道菜，包含米饭和当日汤品。', 1);
GO

/* 每个分店当天的汤品。 */
INSERT INTO dbo.daily_soups (branch_id, soup_name, supply_date, is_available)
VALUES
(1, N'紫菜蛋花汤', CAST(GETDATE() AS DATE), 1),
(2, N'西红柿鸡蛋汤', CAST(GETDATE() AS DATE), 1);
GO

/* 演示折扣规则：鱼香肉丝 8 折，可乐 9 折。 */
INSERT INTO dbo.discount_rules (target_type, target_id, discount_rate, start_date, end_date, approved_by_id, is_active, created_at)
VALUES
('dish', 2, 0.80, CAST(GETDATE() AS DATE), DATEADD(DAY, 30, CAST(GETDATE() AS DATE)), 1, 1, SYSDATETIME()),
('drink', 1, 0.90, CAST(GETDATE() AS DATE), DATEADD(DAY, 30, CAST(GETDATE() AS DATE)), 1, 1, SYSDATETIME());
GO
