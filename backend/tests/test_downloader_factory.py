"""
下载器工厂测试
"""
import pytest
from unittest.mock import Mock, patch

from app.services.downloader_factory import DownloaderFactory, SmartDownloaderFactory
from app.core.interfaces import VideoDownloader, PlatformType, VideoMetadata


class MockDownloader(VideoDownloader):
    """模拟下载器"""
    
    def __init__(self, platform: PlatformType):
        self._platform = platform
    
    @property
    def platform(self) -> PlatformType:
        return self._platform
    
    def validate_url(self, url: str) -> bool:
        return self._platform.value in url.lower()
    
    def extract_video_id(self, url: str) -> str:
        return "test_video_id"
    
    def get_metadata(self, url: str) -> VideoMetadata:
        return VideoMetadata(
            video_id="test_video_id",
            title="Test Video",
            duration=300,
            author="Test Author",
            platform=self._platform.value
        )
    
    def download(self, url: str, options):
        pass


class TestDownloaderFactory:
    """下载器工厂测试"""
    
    def test_factory_initialization(self):
        """测试工厂初始化"""
        factory = DownloaderFactory()
        assert factory is not None
        assert not factory._initialized
    
    @patch('app.services.downloader_factory.downloader_registry')
    def test_get_downloader_lazy_init(self, mock_registry):
        """测试懒加载初始化"""
        mock_registry.get.return_value = MockDownloader(PlatformType.BILIBILI)
        
        factory = DownloaderFactory()
        downloader = factory.get_downloader("bilibili")
        
        assert downloader is not None
        assert factory._initialized
    
    @patch('app.services.downloader_factory.downloader_registry')
    def test_get_supported_platforms(self, mock_registry):
        """测试获取支持的平台列表"""
        mock_registry.get_supported_platforms.return_value = ["bilibili", "youtube"]
        
        factory = DownloaderFactory()
        platforms = factory.get_supported_platforms()
        
        assert "bilibili" in platforms
        assert "youtube" in platforms
    
    def test_is_platform_supported(self):
        """测试平台支持检查"""
        factory = DownloaderFactory()
        
        # 模拟支持的平台
        with patch.object(factory, 'get_downloader') as mock_get:
            mock_get.return_value = MockDownloader(PlatformType.BILIBILI)
            assert factory.is_platform_supported("bilibili")
            
            mock_get.return_value = None
            assert not factory.is_platform_supported("unsupported")
    
    def test_validate_platform_url(self):
        """测试平台URL验证"""
        factory = DownloaderFactory()
        mock_downloader = MockDownloader(PlatformType.BILIBILI)
        
        with patch.object(factory, 'get_downloader', return_value=mock_downloader):
            result = factory.validate_platform_url("bilibili", "https://bilibili.com/test")
            assert result is True
            
            result = factory.validate_platform_url("bilibili", "https://youtube.com/test")
            assert result is False
    
    def test_get_platform_info(self):
        """测试获取平台信息"""
        factory = DownloaderFactory()
        
        with patch.object(factory, 'get_supported_platforms', return_value=["bilibili"]):
            with patch.object(factory, 'get_downloader') as mock_get:
                mock_get.return_value = MockDownloader(PlatformType.BILIBILI)
                
                info = factory.get_platform_info()
                assert "bilibili" in info
                assert info["bilibili"]["supported"] is True


class TestSmartDownloaderFactory:
    """智能下载器工厂测试"""
    
    def test_auto_detect_bilibili(self):
        """测试自动检测B站链接"""
        factory = SmartDownloaderFactory()
        
        with patch.object(factory, 'validate_platform_url') as mock_validate:
            # 模拟验证结果
            def side_effect(platform, url):
                return platform == "bilibili" and "bilibili" in url
            mock_validate.side_effect = side_effect
            
            with patch.object(factory, 'get_supported_platforms', return_value=["bilibili", "youtube"]):
                platform = factory.auto_detect_platform("https://bilibili.com/video/BV123")
                assert platform == "bilibili"
    
    def test_auto_detect_domain_fallback(self):
        """测试域名备选识别"""
        factory = SmartDownloaderFactory()
        
        with patch.object(factory, 'validate_platform_url', return_value=False):
            with patch.object(factory, 'get_supported_platforms', return_value=["bilibili"]):
                with patch('app.constants.url_patterns.URLPatterns.is_supported_url', return_value=True):
                    platform = factory.auto_detect_platform("https://bilibili.com/test")
                    assert platform == "bilibili"
    
    def test_auto_detect_unknown(self):
        """测试无法识别的URL"""
        factory = SmartDownloaderFactory()
        
        with patch.object(factory, 'validate_platform_url', return_value=False):
            with patch.object(factory, 'get_supported_platforms', return_value=["bilibili"]):
                with patch('app.constants.url_patterns.URLPatterns.is_supported_url', return_value=False):
                    platform = factory.auto_detect_platform("https://unknown-platform.com/test")
                    assert platform is None
    
    def test_get_auto_downloader(self):
        """测试自动获取下载器"""
        factory = SmartDownloaderFactory()
        mock_downloader = MockDownloader(PlatformType.BILIBILI)
        
        with patch.object(factory, 'auto_detect_platform', return_value="bilibili"):
            with patch.object(factory, 'get_downloader', return_value=mock_downloader):
                downloader = factory.get_auto_downloader("https://bilibili.com/test")
                assert downloader is not None
                assert downloader.platform == PlatformType.BILIBILI
    
    def test_get_auto_downloader_unknown(self):
        """测试无法识别URL的自动获取"""
        factory = SmartDownloaderFactory()
        
        with patch.object(factory, 'auto_detect_platform', return_value=None):
            downloader = factory.get_auto_downloader("https://unknown.com/test")
            assert downloader is None


class TestDownloaderRegistry:
    """下载器注册表测试"""
    
    def test_register_and_get(self):
        """测试注册和获取下载器"""
        from app.services.downloader_factory import downloader_registry
        
        # 清空注册表
        downloader_registry._downloaders.clear()
        
        mock_downloader = MockDownloader(PlatformType.BILIBILI)
        downloader_registry.register("bilibili", mock_downloader)
        
        retrieved = downloader_registry.get("bilibili")
        assert retrieved is mock_downloader
        
        # 测试不存在的平台
        assert downloader_registry.get("nonexistent") is None
    
    def test_get_supported_platforms(self):
        """测试获取支持的平台列表"""
        from app.services.downloader_factory import downloader_registry
        
        downloader_registry._downloaders.clear()
        
        mock_downloader = MockDownloader(PlatformType.BILIBILI)
        downloader_registry.register("bilibili", mock_downloader)
        
        platforms = downloader_registry.get_supported_platforms()
        assert "bilibili" in platforms
    
    def test_unregister(self):
        """测试注销下载器"""
        from app.services.downloader_factory import downloader_registry
        
        downloader_registry._downloaders.clear()
        
        mock_downloader = MockDownloader(PlatformType.BILIBILI)
        downloader_registry.register("bilibili", mock_downloader)
        
        assert downloader_registry.get("bilibili") is not None
        
        downloader_registry.unregister("bilibili")
        assert downloader_registry.get("bilibili") is None


if __name__ == "__main__":
    pytest.main([__file__])