/*
    03_views_procedures_triggers.sql
    --------------------------------
    作用：
    1. 提供课程设计可展示的视图；
    2. 演示存储过程封装查询/更新逻辑；
    3. 通过触发器补充更新时间维护与日期校验。
*/

USE FastFoodOrderDB;
GO

/* 订单摘要视图：适合后台列表页或报表直接读取。 */
IF OBJECT_ID(N'dbo.vw_order_summary', N'V') IS NOT NULL DROP VIEW dbo.vw_order_summary;
GO
CREATE VIEW dbo.vw_order_summary
AS
SELECT
    o.id,
    o.order_no,
    u.full_name AS customer_name,
    b.name AS branch_name,
    o.status,
    o.total_amount,
    o.created_at,
    o.updated_at
FROM dbo.orders AS o
INNER JOIN dbo.users AS u ON o.user_id = u.id
INNER JOIN dbo.branches AS b ON o.branch_id = b.id;
GO

/* 当前有效折扣视图：过滤掉停用或超出有效期的折扣。 */
IF OBJECT_ID(N'dbo.vw_active_discounts', N'V') IS NOT NULL DROP VIEW dbo.vw_active_discounts;
GO
CREATE VIEW dbo.vw_active_discounts
AS
SELECT
    d.id,
    d.target_type,
    d.target_id,
    d.discount_rate,
    d.start_date,
    d.end_date,
    u.full_name AS approved_by_name
FROM dbo.discount_rules AS d
INNER JOIN dbo.users AS u ON d.approved_by_id = u.id
WHERE d.is_active = 1
  AND CAST(GETDATE() AS DATE) BETWEEN d.start_date AND d.end_date;
GO

/* 按分店读取当天汤品。 */
IF OBJECT_ID(N'dbo.sp_get_branch_today_soup', N'P') IS NOT NULL DROP PROCEDURE dbo.sp_get_branch_today_soup;
GO
CREATE PROCEDURE dbo.sp_get_branch_today_soup
    @branch_id INT
AS
BEGIN
    SET NOCOUNT ON;

    SELECT TOP (1)
        branch_id,
        soup_name,
        supply_date
    FROM dbo.daily_soups
    WHERE branch_id = @branch_id
      AND supply_date = CAST(GETDATE() AS DATE)
      AND is_available = 1
    ORDER BY id DESC;
END
GO

/* 封装订单状态更新，并返回更新后的订单摘要。 */
IF OBJECT_ID(N'dbo.sp_update_order_status', N'P') IS NOT NULL DROP PROCEDURE dbo.sp_update_order_status;
GO
CREATE PROCEDURE dbo.sp_update_order_status
    @order_id INT,
    @status VARCHAR(20)
AS
BEGIN
    SET NOCOUNT ON;

    UPDATE dbo.orders
    SET status = @status,
        updated_at = SYSDATETIME()
    WHERE id = @order_id;

    SELECT * FROM dbo.vw_order_summary WHERE id = @order_id;
END
GO

/* 查询某个顾客的历史订单。 */
IF OBJECT_ID(N'dbo.sp_get_customer_order_history', N'P') IS NOT NULL DROP PROCEDURE dbo.sp_get_customer_order_history;
GO
CREATE PROCEDURE dbo.sp_get_customer_order_history
    @user_id INT
AS
BEGIN
    SET NOCOUNT ON;

    SELECT *
    FROM dbo.vw_order_summary
    WHERE id IN (SELECT id FROM dbo.orders WHERE user_id = @user_id)
    ORDER BY created_at DESC;
END
GO

/* 订单更新后自动刷新 updated_at，避免业务层漏写。 */
IF OBJECT_ID(N'dbo.trg_orders_set_updated_at', N'TR') IS NOT NULL DROP TRIGGER dbo.trg_orders_set_updated_at;
GO
CREATE TRIGGER dbo.trg_orders_set_updated_at
ON dbo.orders
AFTER UPDATE
AS
BEGIN
    SET NOCOUNT ON;

    UPDATE o
    SET updated_at = SYSDATETIME()
    FROM dbo.orders AS o
    INNER JOIN inserted AS i ON o.id = i.id;
END
GO

/* 折扣日期校验：结束日期不能早于开始日期。 */
IF OBJECT_ID(N'dbo.trg_discount_date_validation', N'TR') IS NOT NULL DROP TRIGGER dbo.trg_discount_date_validation;
GO
CREATE TRIGGER dbo.trg_discount_date_validation
ON dbo.discount_rules
AFTER INSERT, UPDATE
AS
BEGIN
    SET NOCOUNT ON;

    IF EXISTS (
        SELECT 1
        FROM inserted
        WHERE end_date < start_date
    )
    BEGIN
        RAISERROR (N'折扣结束日期不能早于开始日期。', 16, 1);
        ROLLBACK TRANSACTION;
        RETURN;
    END
END
GO
