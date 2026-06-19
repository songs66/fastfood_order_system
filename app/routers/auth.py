"""登录、注册与退出登录路由。"""

from fastapi import APIRouter, Depends, Form, Request
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import flash, get_current_user, redirect, render
from app.models import User
from app.security import hash_password, verify_password


router = APIRouter(prefix="/auth", tags=["auth"])


@router.get("/login")
def login_page(request: Request, current_user=Depends(get_current_user)):
    """展示登录页；已登录用户直接回首页。"""

    if current_user is not None:
        return redirect("/")
    return render(request, "auth/login.html", {"title": "登录"})


@router.post("/login")
def login(
    request: Request,
    username: str = Form(...),
    password: str = Form(...),
    db: Session = Depends(get_db),
):
    """校验账号密码并建立 Session。"""

    normalized_username = username.strip()
    user = db.query(User).filter(User.username == normalized_username).first()
    if user is None or not verify_password(password, user.password_hash):
        flash(request, "用户名或密码错误。", "danger")
        return redirect("/auth/login")
    if not user.is_active:
        flash(request, "该账号已被停用。", "danger")
        return redirect("/auth/login")

    request.session["user_id"] = user.id
    flash(request, f"欢迎回来，{user.full_name}。", "success")
    if user.role == "manager":
        return redirect("/manager")
    return redirect("/menu")


@router.get("/register")
def register_page(request: Request, current_user=Depends(get_current_user)):
    """展示注册页；已登录用户不需要重复注册。"""

    if current_user is not None:
        return redirect("/")
    return render(request, "auth/register.html", {"title": "注册"})


@router.post("/register")
def register(
    request: Request,
    username: str = Form(...),
    password: str = Form(...),
    confirm_password: str = Form(...),
    full_name: str = Form(...),
    phone: str = Form(""),
    address: str = Form(""),
    db: Session = Depends(get_db),
):
    """创建顾客账号。"""

    username = username.strip()
    normalized_name = full_name.strip()
    if not username:
        flash(request, "用户名不能为空。", "danger")
        return redirect("/auth/register")
    if not normalized_name:
        flash(request, "姓名不能为空。", "danger")
        return redirect("/auth/register")
    if password != confirm_password:
        flash(request, "两次输入的密码不一致。", "danger")
        return redirect("/auth/register")
    if len(password) < 6:
        flash(request, "密码长度至少 6 位。", "danger")
        return redirect("/auth/register")
    if db.query(User).filter(User.username == username).first():
        flash(request, "用户名已存在，请更换。", "danger")
        return redirect("/auth/register")

    user = User(
        username=username,
        password_hash=hash_password(password),
        full_name=normalized_name,
        phone=phone.strip() or None,
        address=address.strip() or None,
        role="customer",
    )
    db.add(user)
    db.commit()

    flash(request, "注册成功，请登录后下单。", "success")
    return redirect("/auth/login")


@router.post("/logout")
def logout(request: Request):
    """清空 Session。"""

    request.session.clear()
    flash(request, "你已退出登录。", "info")
    return redirect("/")
