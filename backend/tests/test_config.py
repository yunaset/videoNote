"""
配置管理测试
"""
import pytest
import os
import tempfile
from pathlib import Path

from app.core.config import Settings, TestSettings, get_settings, reload_settings, ConfigValidator


class TestSettings:
    """设置测试类"""
    
    def test_default_settings(self):
        """测试默认设置"""
        settings = Settings()
        
        assert settings.app_name == "BiliNote"
        assert settings.app_version == "1.0.0"
        assert settings.backend_port == 8483
        assert settings.transcriber_type.value == "mlx-whisper"
    
    def test_environment_variables(self, monkeypatch):
        """测试环境变量覆盖"""
        # 设置环境变量
        monkeypatch.setenv("BACKEND_PORT", "9000")
        monkeypatch.setenv("TRANSCRIBER_TYPE", "fast-whisper")
        
        settings = Settings()
        assert settings.backend_port == 9000
        assert settings.transcriber_type.value == "fast-whisper"
    
    def test_directory_creation(self):
        """测试目录创建"""
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            
            settings = Settings(
                note_output_dir=temp_path / "notes",
                upload_dir=temp_path / "uploads",
                log_dir=temp_path / "logs"
            )
            
            # 验证目录是否创建
            assert settings.note_output_dir.exists()
            assert settings.upload_dir.exists() 
            assert settings.log_dir.exists()
    
    def test_backend_base_url(self):
        """测试后端基础URL"""
        settings = Settings(
            api_base_url="http://localhost",
            backend_port=8484
        )
        
        assert settings.backend_base_url == "http://localhost:8484"
    
    def test_environment_detection(self):
        """测试环境检测"""
        dev_settings = Settings()
        assert dev_settings.is_development
        assert not dev_settings.is_production
        assert not dev_settings.is_testing
    
    def test_cors_origins_parsing(self):
        """测试CORS源解析"""
        # 字符串形式
        settings = Settings(cors_origins="http://localhost,http://127.0.0.1")
        assert isinstance(settings.cors_origins, list)
        assert len(settings.cors_origins) == 2
        
        # 列表形式  
        settings = Settings(cors_origins=["http://localhost"])
        assert isinstance(settings.cors_origins, list)
        assert len(settings.cors_origins) == 1


class TestTestSettings:
    """测试环境设置测试"""
    
    def test_test_settings_override(self):
        """测试测试环境设置覆盖"""
        test_settings = TestSettings()
        
        assert test_settings.is_testing
        assert "test_" in test_settings.database_url
        assert test_settings.log_level == "DEBUG"


class TestConfigValidator:
    """配置验证器测试"""
    
    def test_validate_all_success(self):
        """测试配置验证成功"""
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            
            # 创建测试设置
            settings = Settings(
                note_output_dir=temp_path / "notes",
                upload_dir=temp_path / "uploads", 
                log_dir=temp_path / "logs",
                backend_port=8484,
                max_upload_size=1024
            )
            
            # 模拟get_settings返回测试设置
            import app.core.config
            original_get_settings = app.core.config.get_settings
            app.core.config.get_settings = lambda: settings
            
            try:
                errors = ConfigValidator.validate_all()
                assert len(errors) == 0
            finally:
                app.core.config.get_settings = original_get_settings
    
    def test_validate_invalid_port(self):
        """测试无效端口验证"""
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            
            settings = Settings(
                note_output_dir=temp_path / "notes",
                upload_dir=temp_path / "uploads",
                log_dir=temp_path / "logs", 
                backend_port=999999,  # 无效端口
                max_upload_size=1024
            )
            
            import app.core.config
            original_get_settings = app.core.config.get_settings
            app.core.config.get_settings = lambda: settings
            
            try:
                errors = ConfigValidator.validate_all()
                assert len(errors) > 0
                assert any("端口" in error for error in errors)
            finally:
                app.core.config.get_settings = original_get_settings
    
    def test_validate_invalid_upload_size(self):
        """测试无效上传大小验证"""
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            
            settings = Settings(
                note_output_dir=temp_path / "notes",
                upload_dir=temp_path / "uploads",
                log_dir=temp_path / "logs",
                backend_port=8484,
                max_upload_size=0  # 无效大小
            )
            
            import app.core.config
            original_get_settings = app.core.config.get_settings
            app.core.config.get_settings = lambda: settings
            
            try:
                errors = ConfigValidator.validate_all()
                assert len(errors) > 0
                assert any("上传文件大小" in error for error in errors)
            finally:
                app.core.config.get_settings = original_get_settings


class TestConfigSingleton:
    """配置单例测试"""
    
    def test_singleton_behavior(self):
        """测试单例行为"""
        settings1 = get_settings()
        settings2 = get_settings()
        
        assert settings1 is settings2
    
    def test_reload_settings(self):
        """测试重新加载设置"""
        original_settings = get_settings()
        
        # 重新加载
        reloaded_settings = reload_settings()
        
        # 应该是不同的实例
        assert original_settings is not reloaded_settings
        
        # 但是新的get_settings应该返回重新加载的实例
        current_settings = get_settings()
        assert current_settings is reloaded_settings


if __name__ == "__main__":
    pytest.main([__file__])