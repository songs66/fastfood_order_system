"""站点公共页与健康检查路由。"""

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.database import check_database_connection, get_db
from app.dependencies import get_current_user, render
from app.models import Order


router = APIRouter(tags=["site"])


@router.get("/")
def index(
    request: Request,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """首页。

    已登录用户会额外看到自己的最近订单，便于快速回到订单详情页。
    """

    recent_orders = []
    if current_user is not None:
        recent_orders = (
            db.query(Order)
            .filter(Order.user_id == current_user.id)
            .order_by(Order.created_at.desc())
            .limit(5)
            .all()
        )
    return render(
        request,
        "index.html",
        {
            "title": "首页",
            "recent_orders": recent_orders,
        },
        current_user=current_user,
    )


@router.get("/health")
def health():
    """应用存活检查。"""

    return {"status": "ok", "message": "FastAPI service is running"}


@router.get("/db-check")
def db_check():
    """数据库连接检查。"""

    db_name = check_database_connection()
    return {
        "status": "ok",
        "message": "Database connection succeeded",
        "database": db_name,
    }
