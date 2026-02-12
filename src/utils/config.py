"""Configuration management."""
from pydantic_settings import BaseSettings
from pathlib import Path


class Settings(BaseSettings):
    """Application settings."""
    
    # GEE Configuration
    gee_project_id: str = "your-gee-project-id"
    gee_service_account_email: str = ""
    gee_service_account_key_path: str = "config/gee-service-account.json"
    
    # API Configuration
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    api_reload: bool = True
    
    # CFAR Detection Parameters
    cfar_guard_cells: int = 4
    cfar_background_cells: int = 30
    cfar_false_alarm_rate: float = 0.00001
    
    # Preprocessing Parameters
    speckle_filter_size: int = 7
    land_mask_buffer_m: int = 200
    min_ship_size_pixels: int = 3
    
    # Data Paths
    data_dir: str = "data"
    downloads_dir: str = "data/downloads"
    results_dir: str = "data/results"
    cache_dir: str = "data/cache"
    
    # Logging
    log_level: str = "INFO"
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


# Global settings instance
settings = Settings()


def ensure_directories():
    """Ensure required directories exist."""
    dirs = [
        settings.data_dir,
        settings.downloads_dir,
        settings.results_dir,
        settings.cache_dir,
    ]
    for dir_path in dirs:
        Path(dir_path).mkdir(parents=True, exist_ok=True)
