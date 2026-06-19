"""数据库连接与会话工厂。

这个模块只负责三件事：
1. 创建 SQLAlchemy Engine；
2. 暴露 ORM 基类 Base；
3. 提供 FastAPI 路由可复用的数据库会话依赖。
"""

from collections.abc import Generator

from sqlalchemy import create_engine, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import settings


class Base(DeclarativeBase):
    """全项目 ORM 模型共同继承的基类。"""


# 项目只需要一个全局 Engine；开启 pool_pre_ping 以避免空闲连接失效后首次查询报错。
engine = create_engine(
    settings.database_url,
    echo=False,
    pool_pre_ping=True,
)

# 关闭 autocommit / autoflush，保持显式提交事务的习惯，便于课程设计项目排查数据写入流程。
SessionLocal = sessionmaker(
    bind=engine,
    autocommit=False,
    autoflush=False,
    expire_on_commit=False,
)


def get_db() -> Generator[Session, None, None]:
    """为每个请求创建独立 Session，并在请求结束后统一释放。"""

    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def check_database_connection() -> str:
    """执行一条轻量 SQL，返回当前连接到的数据库名。"""

    with engine.connect() as conn:
        result = conn.execute(text("SELECT DB_NAME() AS db_name"))
        row = result.mappings().first()
        return row["db_name"]
