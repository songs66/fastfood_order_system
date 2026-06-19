"""项目配置读取。

所有环境变量都集中在这里声明，避免在业务代码中散落字符串常量。
"""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """运行时配置。"""

    app_name: str = "快餐订购系统"
    database_url: str
    secret_key: str = "fastfood-order-system-secret-key"
    session_cookie: str = "fastfood_order_session"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()
