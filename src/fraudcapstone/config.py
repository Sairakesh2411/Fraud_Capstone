import os
from functools import lru_cache
from pathlib import Path


class Settings:
    def __init__(self) -> None:
        self.db_path = os.getenv("FRAUDCAPSTONE_DB_PATH", "./fraudcapstone.db")
        self.policy_dir = Path(os.getenv("FRAUDCAPSTONE_POLICY_DIR", "./data/policies"))
        self.customer_api_key = os.getenv("FRAUDCAPSTONE_CUSTOMER_API_KEY", "demo-customer-key")
        self.analyst_api_key = os.getenv("FRAUDCAPSTONE_ANALYST_API_KEY", "demo-analyst-key")
        self.admin_api_key = os.getenv("FRAUDCAPSTONE_ADMIN_API_KEY", "demo-admin-key")
        self.environment = os.getenv("FRAUDCAPSTONE_ENV", "local")


@lru_cache
def get_settings() -> Settings:
    return Settings()
