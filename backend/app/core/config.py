"""
统一配置管理系统
使用Pydantic进行配置验证和类型检查
"""
import os
from pathlib import Path
from typing import Optional, List
from pydantic_settings import BaseSettings
from pydantic import Field, field_validator
from enum import Enum


class Environment(str, Enum):
    """环境类型"""
    DEVELOPMENT = "development"
    PRODUCTION = "production"
    TESTING = "testing"


class TranscriberType(str, Enum):
    """转录器类型"""
    MLX_WHISPER = "mlx-whisper"
    FAST_WHISPER = "fast-whisper" 
    PARALLEL = "parallel"


class DownloadQuality(str, Enum):
    """下载质量"""
    FAST = "fast"
    MEDIUM = "medium"
    SLOW = "slow"


class Settings(BaseSettings):
    """应用配置类"""
    
    # 应用基础配置
    app_name: str = "BiliNote"
    app_version: str = "1.0.0"
    environment: Environment = Environment.DEVELOPMENT
    debug: bool = False
    
    # 服务器配置
    api_base_url: str = Field(default="http://localhost", env="API_BASE_URL")
    backend_port: int = Field(default=8483, env="BACKEND_PORT")
    frontend_url: str = Field(default="http://localhost:3000", env="FRONTEND_URL")
    
    # 数据库配置
    database_url: str = Field(default="sqlite:///bili_note.db", env="DATABASE_URL")
    database_echo: bool = Field(default=False, env="DATABASE_ECHO")
    
    # 文件存储配置
    note_output_dir: Path = Field(default_factory=lambda: Path("note_results"), env="NOTE_OUTPUT_DIR")
    upload_dir: Path = Field(default_factory=lambda: Path("uploads"), env="UPLOAD_DIR")
    image_output_dir: Path = Field(default_factory=lambda: Path("static/screenshots"), env="IMAGE_OUTPUT_DIR")
    image_base_url: str = Field(default="/static/screenshots", env="IMAGE_BASE_URL")
    max_upload_size: int = Field(default=100 * 1024 * 1024, env="MAX_UPLOAD_SIZE")  # 100MB
    
    # 转录配置
    transcriber_type: TranscriberType = Field(default=TranscriberType.MLX_WHISPER, env="TRANSCRIBER_TYPE")
    whisper_model_size: str = Field(default="large-v3-turbo", env="WHISPER_MODEL_SIZE")
    
    # 日志配置
    log_level: str = Field(default="INFO", env="LOG_LEVEL")
    log_dir: Path = Field(default_factory=lambda: Path("logs"), env="LOG_DIR")
    log_max_bytes: int = Field(default=10 * 1024 * 1024, env="LOG_MAX_BYTES")  # 10MB
    log_backup_count: int = Field(default=5, env="LOG_BACKUP_COUNT")
    
    # API限流配置
    rate_limit_enabled: bool = False
    rate_limit_per_minute: int = 60
    
    # CORS配置
    cors_origins: List[str] = [
        "http://localhost",
        "http://127.0.0.1", 
        "http://tauri.localhost"
    ]
    cors_allow_credentials: bool = True
    cors_allow_methods: List[str] = ["GET", "POST", "PUT", "DELETE"]
    cors_allow_headers: List[str] = ["*"]
    
    # GPT配置
    default_gpt_model: str = "gpt-3.5-turbo"
    gpt_timeout: int = 30
    
    # 安全配置
    secret_key: Optional[str] = None
    access_token_expire_minutes: int = 30
    
    # 缓存配置
    cache_enabled: bool = True
    cache_ttl: int = 3600  # 1小时
    redis_url: Optional[str] = None
    
    @field_validator('note_output_dir', 'upload_dir', 'image_output_dir', 'log_dir')
    @classmethod
    def create_directories(cls, v):
        """确保目录存在"""
        if isinstance(v, str):
            v = Path(v)
        v.mkdir(parents=True, exist_ok=True)
        return v
    
    @field_validator('database_url')
    @classmethod
    def validate_database_url(cls, v):
        """验证数据库URL"""
        if not v:
            raise ValueError("数据库URL不能为空")
        return v
    
    @field_validator('cors_origins')
    @classmethod
    def validate_cors_origins(cls, v):
        """验证CORS源"""
        if not isinstance(v, list):
            return v.split(',') if isinstance(v, str) else []
        return v
    
    @property
    def backend_base_url(self) -> str:
        """后端完整URL"""
        return f"{self.api_base_url}:{self.backend_port}"
    
    @property
    def is_development(self) -> bool:
        """是否为开发环境"""
        return self.environment == Environment.DEVELOPMENT
    
    @property
    def is_production(self) -> bool:
        """是否为生产环境"""
        return self.environment == Environment.PRODUCTION
    
    @property
    def is_testing(self) -> bool:
        """是否为测试环境"""
        return self.environment == Environment.TESTING
    
    model_config = {
        "env_file": ".env",
        "env_file_encoding": "utf-8",
        "case_sensitive": False,
        "env_prefix": "",
        "extra": "forbid",
    }


class TestSettings(Settings):
    """测试环境专用配置"""
    environment: Environment = Environment.TESTING
    database_url: str = "sqlite:///test_bili_note.db"
    note_output_dir: Path = Field(default_factory=lambda: Path("test_note_results"))
    log_level: str = "DEBUG"


# 全局配置实例
_settings = None

def get_settings() -> Settings:
    """获取配置实例（单例模式）"""
    global _settings
    if _settings is None:
        # 根据环境变量决定使用哪个配置类
        env = os.getenv("ENVIRONMENT", "development").lower()
        if env == "testing":
            _settings = TestSettings()
        else:
            _settings = Settings()
    return _settings


# 便捷访问
settings = get_settings()


def reload_settings():
    """重新加载配置（主要用于测试）"""
    global _settings
    _settings = None
    return get_settings()


# 配置验证器
class ConfigValidator:
    """配置验证器"""
    
    @staticmethod
    def validate_all() -> List[str]:
        """验证所有配置项，返回错误列表"""
        errors = []
        config = get_settings()
        
        try:
            # 验证必需的目录是否可写
            test_dirs = [
                config.note_output_dir,
                config.upload_dir,
                config.log_dir
            ]
            
            for dir_path in test_dirs:
                if not dir_path.exists():
                    errors.append(f"目录不存在: {dir_path}")
                elif not os.access(dir_path, os.W_OK):
                    errors.append(f"目录无写入权限: {dir_path}")
            
            # 验证文件大小限制
            if config.max_upload_size <= 0:
                errors.append("上传文件大小限制必须大于0")
            
            # 验证端口范围
            if not (1 <= config.backend_port <= 65535):
                errors.append("后端端口必须在1-65535范围内")
                
        except Exception as e:
            errors.append(f"配置验证异常: {str(e)}")
        
        return errors
    
    @staticmethod
    def print_config_summary():
        """打印配置摘要"""
        config = get_settings()
        print(f"""
=== {config.app_name} 配置摘要 ===
环境: {config.environment}
后端地址: {config.backend_base_url}
数据库: {config.database_url}
转录器: {config.transcriber_type}
输出目录: {config.note_output_dir}
日志级别: {config.log_level}
调试模式: {config.debug}
=========================""")