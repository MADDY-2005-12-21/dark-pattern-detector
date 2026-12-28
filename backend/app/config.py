from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[2]

class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="DPD_",
        env_file=".env",
        extra="ignore",
    )

    database_url: str = "sqlite:///./dpd.sqlite3"
    yolo_weights: str = str(PROJECT_ROOT / "ml" / "weights" / "best.pt")
    yolo_conf: float = 0.25
    yolo_imgsz: int = 640
    storage_dir: str = "./storage"
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173,https://dark-pattern-detector-dashboard.vercel.app"

settings = Settings()
