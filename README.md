# 快餐订购系统

数据库与信息管理技术课程设计第 11 题：快餐订购系统。

项目技术栈：

- 后端：Python + FastAPI
- 数据库：SQL Server
- ORM：SQLAlchemy + pyodbc
- 前端：Jinja2 Templates + Bootstrap 5
- 认证：Session / Cookie
- 密码加密：passlib[bcrypt]

## 已实现功能

- 顾客注册、登录、退出
- 菜单浏览与菜品筛选
- 普通菜品下单，并支持附加调料
- 饮料下单
- 两菜/三菜套餐定制
- 购物车维护
- 提交订单并选择门店
- 订单列表、订单详情、取消未完成订单
- 经理后台查看销售概览
- 经理处理订单状态
- 经理维护门店、每日汤品、菜品、调料、饮料、套餐
- 经理配置折扣规则

## 目录结构

```text
app/
  core/
  routers/
  database.py
  dependencies.py
  init_db.py
  main.py
  models.py
  security.py
  services.py
sql/
  00_create_database.sql
  01_schema.sql
  02_seed_data.sql
  03_views_procedures_triggers.sql
static/
templates/
```

## 数据库初始化说明

当前项目已经统一为一套初始化方案：**只以 `sql/` 目录中的 SQL 脚本为准**。

初始化脚本职责划分如下：

- [sql/00_create_database.sql](sql/00_create_database.sql)：创建 `FastFoodOrderDB`
- [sql/01_schema.sql](sql/01_schema.sql)：创建全部表结构、主外键、检查约束、索引
- [sql/02_seed_data.sql](sql/02_seed_data.sql)：写入课程设计演示数据
- [sql/03_views_procedures_triggers.sql](sql/03_views_procedures_triggers.sql)：创建视图、存储过程、触发器

[app/init_db.py](app/init_db.py) 会按以上顺序一键执行整套脚本，不再使用 SQLAlchemy `create_all()` 建表。

这意味着：

- 数据库对象不是“访问到哪个表才建哪个表”
- 也不是启动 `uvicorn` 时自动按需建表
- 正确方式是先执行一次初始化脚本，再启动 Web 服务
- 初始化脚本会重建表结构并重新写入演示数据，不适合直接用于保留正式业务数据

## 运行方式

1. 创建并激活虚拟环境
2. 安装依赖

```powershell
pip install -r requirements.txt
```

3. 确认 `.env` 中的数据库连接字符串正确

4. 一键初始化数据库

```powershell
.venv\Scripts\python.exe -m app.init_db
```

5. 启动项目

```powershell
uvicorn app.main:app --reload
```

## 默认测试账号

- 顾客：`zhangsan / 123456`
- 经理：`admin / 123456`

## 主要页面

- 首页：`/`
- 登录：`/auth/login`
- 注册：`/auth/register`
- 菜单：`/menu`
- 购物车：`/cart`
- 我的订单：`/orders`
- 经理后台：`/manager`

## 补充说明

- 课程设计中的在线支付未实现，系统按“取餐后付款”或“送达后付款”处理
- 视图、存储过程、触发器已纳入统一初始化流程，便于后续撰写数据库课程设计报告
