"""FastAPI 应用入口。"""

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware

from app.core.config import settings
from app.routers import auth, cart, manager, menu, orders, site


app = FastAPI(
    title=settings.app_name,
    description="Fast food ordering system for the database course project",
    version="1.0.0",
)

# 课程设计项目只需要基于 Cookie 的会话认证，因此直接使用 SessionMiddleware。
app.add_middleware(
    SessionMiddleware,
    secret_key=settings.secret_key,
    session_cookie=settings.session_cookie,
    max_age=60 * 60 * 12,
    same_site="lax",
    https_only=False,
)

app.mount("/static", StaticFiles(directory="static"), name="static")

# 路由按业务域拆分，入口文件只负责注册，不承载业务逻辑。
app.include_router(site.router)
app.include_router(auth.router)
app.include_router(menu.router)
app.include_router(cart.router)
app.include_router(orders.router)
app.include_router(manager.router)
