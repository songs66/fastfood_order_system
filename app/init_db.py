"""统一初始化 SQL Server 数据库。

这个模块是项目唯一的数据库初始化入口，负责按固定顺序执行 `sql/` 目录下的脚本：
1. `00_create_database.sql`：创建项目数据库；
2. `01_schema.sql`：重建全部表结构；
3. `02_seed_data.sql`：写入演示数据；
4. `03_views_procedures_triggers.sql`：创建视图、存储过程和触发器。

这样可以避免此前同时维护两套初始化逻辑的问题：
- 一套来自 SQLAlchemy `create_all()`；
- 一套来自 `sql/` 目录中的 SQL 脚本。

现在统一以 SQL 脚本为准，初始化结果更接近课程设计最终交付形态，
也更适合后续继续补充 E-R 图、触发器、存储过程等数据库设计文档。
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.engine.url import URL, make_url
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import settings


# 项目根目录与 SQL 脚本目录。初始化时统一从这里按顺序读取脚本文件。
PROJECT_ROOT = Path(__file__).resolve().parent.parent
SQL_DIR = PROJECT_ROOT / "sql"

# SQL Server 管理脚本通常使用单独一行的 GO 作为批处理分隔符。
# SQLAlchemy / pyodbc 不认识 GO，所以需要先在 Python 里拆分再逐批执行。
GO_SPLIT_PATTERN = re.compile(r"(?im)^\s*GO\s*(?:--.*)?$")


@dataclass(frozen=True)
class ScriptStep:
    """描述一个初始化步骤。"""

    name: str
    path: Path
    database_scope: str


SCRIPT_STEPS = (
    ScriptStep("创建数据库", SQL_DIR / "00_create_database.sql", "master"),
    ScriptStep("创建表结构", SQL_DIR / "01_schema.sql", "target"),
    ScriptStep("写入种子数据", SQL_DIR / "02_seed_data.sql", "target"),
    ScriptStep("创建视图/过程/触发器", SQL_DIR / "03_views_procedures_triggers.sql", "target"),
)


def build_sqlalchemy_url(database_name: str | None = None) -> URL:
    """基于 `.env` 中的 DATABASE_URL 生成可直接复用的 SQLAlchemy URL。"""

    url = make_url(settings.database_url)
    if database_name is None:
        return url
    return url.set(database=database_name)


def build_engine(database_name: str | None = None) -> Engine:
    """为指定数据库创建 Engine。

    - 初始化 `00_create_database.sql` 时需要连到 `master`；
    - 其余脚本需要连到项目数据库本身。
    """

    return create_engine(
        build_sqlalchemy_url(database_name),
        echo=False,
        pool_pre_ping=True,
    )


def split_batches(script_text: str) -> list[str]:
    """按 SQL Server 的 GO 分隔符拆分批处理。"""

    return [batch.strip() for batch in GO_SPLIT_PATTERN.split(script_text) if batch.strip()]


def execute_script(engine: Engine, step: ScriptStep) -> None:
    """执行单个 SQL 脚本文件。"""

    if not step.path.exists():
        raise FileNotFoundError(f"未找到初始化脚本: {step.path}")

    script_text = step.path.read_text(encoding="utf-8-sig")
    batches = split_batches(script_text)

    print(f"[开始] {step.name}: {step.path.name}")
    with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as conn:
        for index, batch in enumerate(batches, start=1):
            try:
                conn.exec_driver_sql(batch)
            except SQLAlchemyError as exc:
                raise RuntimeError(
                    f"执行失败: {step.path.name} 第 {index} 个批处理出错。\n"
                    f"请检查脚本内容与当前数据库状态。"
                ) from exc
    print(f"[完成] {step.name}: {step.path.name}")


def get_target_database_name() -> str:
    """从 DATABASE_URL 中提取项目数据库名。"""

    database_name = build_sqlalchemy_url().database
    if not database_name:
        raise ValueError("DATABASE_URL 中未配置目标数据库名，无法执行初始化。")
    return database_name


def print_database_summary() -> None:
    """输出初始化后的核心结果，便于快速确认脚本已全部生效。"""

    target_database = get_target_database_name()
    engine = build_engine(target_database)

    try:
        with engine.connect() as conn:
            table_count = conn.execute(
                text("SELECT COUNT(*) FROM sys.tables WHERE schema_id = SCHEMA_ID('dbo')")
            ).scalar_one()
            view_count = conn.execute(
                text("SELECT COUNT(*) FROM sys.views WHERE schema_id = SCHEMA_ID('dbo')")
            ).scalar_one()
            procedure_count = conn.execute(
                text("SELECT COUNT(*) FROM sys.procedures WHERE schema_id = SCHEMA_ID('dbo')")
            ).scalar_one()
            trigger_count = conn.execute(
                text("SELECT COUNT(*) FROM sys.triggers WHERE parent_class_desc = 'OBJECT_OR_COLUMN'")
            ).scalar_one()

        print("")
        print("初始化完成。")
        print(f"数据库: {target_database}")
        print(f"数据表数量: {table_count}")
        print(f"视图数量: {view_count}")
        print(f"存储过程数量: {procedure_count}")
        print(f"触发器数量: {trigger_count}")
        print("默认经理账号: admin / 123456")
        print("默认顾客账号: zhangsan / 123456")
    finally:
        engine.dispose()


def main() -> None:
    """命令行入口：按固定顺序执行整套初始化脚本。"""

    target_database = get_target_database_name()
    master_engine = build_engine("master")
    target_engine = build_engine(target_database)

    try:
        for step in SCRIPT_STEPS:
            engine = master_engine if step.database_scope == "master" else target_engine
            execute_script(engine, step)
        print_database_summary()
    finally:
        master_engine.dispose()
        target_engine.dispose()


if __name__ == "__main__":
    main()
