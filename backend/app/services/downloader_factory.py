"""
改进的下载器工厂
替换原有的SUPPORT_PLATFORM_MAP，提供更好的抽象和管理
"""
from typing import Optional, Dict, List
import logging

from app.core.interfaces import VideoDownloader, PlatformType
from app.core.config import get_settings
from app.downloaders.improved_base import downloader_registry

logger = logging.getLogger(__name__)


class DownloaderFactory:
    """
    下载器工厂类
    负责管理和创建各平台的下载器实例
    """
    
    def __init__(self, config=None):
        self.config = config or get_settings()
        self.logger = logger
        self._initialized = False
    
    def _lazy_init(self):
        """延迟初始化所有下载器"""
        if self._initialized:
            return
        
        try:
            self._register_all_downloaders()
            self._initialized = True
            self.logger.info("所有下载器注册完成")
        except Exception as e:
            self.logger.error(f"下载器初始化失败: {e}")
            raise
    
    def _register_all_downloaders(self):
        """注册所有支持的下载器"""
        # 导入所有下载器并注册
        try:
            # Bilibili
            from app.downloaders.bilibili_downloader import BilibiliDownloader
            downloader_registry.register('bilibili', BilibiliDownloader())
            
            # YouTube  
            from app.downloaders.youtube_downloader import YoutubeDownloader
            downloader_registry.register('youtube', YoutubeDownloader())
            
            # 抖音 - 使用智能下载器（优先级：yt-dlp -> 原生API）
            from app.downloaders.douyin_smart import SmartDouyinDownloader
            smart_douyin = SmartDouyinDownloader()
            downloader_registry.register('douyin', smart_douyin)
            downloader_registry.register('tiktok', smart_douyin)  # 别名
            
            # 快手
            from app.downloaders.kuaishou_downloader import KuaiShouDownloader
            downloader_registry.register('kuaishou', KuaiShouDownloader())
            
            # 小红书
            from app.downloaders.xhs_downloader import XHSDownloader  
            downloader_registry.register('xiaohongshu', XHSDownloader())
            
            # 本地文件
            from app.downloaders.local_downloader import LocalDownloader
            downloader_registry.register('local', LocalDownloader())
            
        except ImportError as e:
            self.logger.warning(f"某些下载器导入失败，可能不可用: {e}")
    
    def get_downloader(self, platform: str) -> Optional[VideoDownloader]:
        """
        根据平台名获取下载器实例
        
        Args:
            platform: 平台名称（不区分大小写）
            
        Returns:
            VideoDownloader实例，如果平台不支持则返回None
        """
        self._lazy_init()
        
        platform = platform.lower().strip()
        downloader = downloader_registry.get(platform)
        
        if not downloader:
            self.logger.warning(f"不支持的平台: {platform}")
            return None
        
        self.logger.debug(f"获取下载器: {platform} -> {type(downloader).__name__}")
        return downloader
    
    def get_supported_platforms(self) -> List[str]:
        """获取所有支持的平台列表"""
        self._lazy_init()
        return downloader_registry.get_supported_platforms()
    
    def is_platform_supported(self, platform: str) -> bool:
        """检查平台是否支持"""
        return self.get_downloader(platform) is not None
    
    def get_platform_info(self) -> Dict[str, Dict]:
        """获取所有平台的信息"""
        self._lazy_init()
        
        info = {}
        for platform in self.get_supported_platforms():
            downloader = self.get_downloader(platform)
            if downloader:
                info[platform] = {
                    'name': platform,
                    'class': type(downloader).__name__,
                    'supported': True
                }
        
        return info
    
    def validate_platform_url(self, platform: str, url: str) -> bool:
        """验证URL是否符合指定平台的格式"""
        downloader = self.get_downloader(platform)
        if not downloader:
            return False
        
        try:
            return downloader.validate_url(url)
        except Exception as e:
            self.logger.error(f"URL验证失败 ({platform}): {e}")
            return False


class SmartDownloaderFactory(DownloaderFactory):
    """
    智能下载器工厂
    可以自动识别URL对应的平台
    """
    
    def auto_detect_platform(self, url: str) -> Optional[str]:
        """
        自动检测URL对应的平台
        
        Args:
            url: 视频URL或分享文本
            
        Returns:
            平台名称，如果无法识别则返回None
        """
        self._lazy_init()
        
        # 预处理URL
        from app.constants.url_patterns import URLPatterns
        clean_url = URLPatterns.extract_url_from_text(url)
        
        # 尝试每个平台的验证
        for platform in self.get_supported_platforms():
            if self.validate_platform_url(platform, clean_url):
                self.logger.info(f"自动识别平台: {url} -> {platform}")
                return platform
        
        # 使用URL模式检查进行备用识别
        if URLPatterns.is_supported_url(clean_url):
            # 基于域名的简单识别
            domain_map = {
                'bilibili.com': 'bilibili',
                'b23.tv': 'bilibili',
                'youtube.com': 'youtube',
                'youtu.be': 'youtube',
                'douyin.com': 'douyin',
                'v.douyin.com': 'douyin',
                'kuaishou.com': 'kuaishou',
                'xiaohongshu.com': 'xiaohongshu',
                'xhslink.com': 'xiaohongshu'
            }
            
            for domain, platform in domain_map.items():
                if domain in clean_url:
                    self.logger.info(f"域名匹配识别: {clean_url} -> {platform}")
                    return platform
        
        self.logger.warning(f"无法识别平台: {url}")
        return None
    
    def get_auto_downloader(self, url: str) -> Optional[VideoDownloader]:
        """
        自动获取适合URL的下载器
        
        Args:
            url: 视频URL或分享文本
            
        Returns:
            VideoDownloader实例，如果无法识别则返回None
        """
        platform = self.auto_detect_platform(url)
        if not platform:
            return None
        
        return self.get_downloader(platform)


# 全局工厂实例
default_downloader_factory = SmartDownloaderFactory()


def get_downloader_factory() -> SmartDownloaderFactory:
    """获取默认的下载器工厂实例"""
    return default_downloader_factory