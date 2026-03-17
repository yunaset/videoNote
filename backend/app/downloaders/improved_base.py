"""
改进的下载器基类实现
遵循接口隔离和依赖倒置原则
"""
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Optional, Dict, Any
import logging

from app.core.interfaces import (
    VideoDownloader, VideoMetadata, DownloadOptions, 
    PlatformType, DownloadError
)
from app.models.audio_model import AudioDownloadResult
from app.constants.url_patterns import URLPatterns

logger = logging.getLogger(__name__)


class ImprovedDownloader(VideoDownloader):
    """改进的下载器基类，实现通用功能"""
    
    def __init__(self, platform: PlatformType):
        self._platform = platform
        self.logger = logger
        
    @property
    def platform(self) -> PlatformType:
        return self._platform
    
    def validate_url(self, url: str) -> bool:
        """验证URL是否为该平台支持的格式"""
        try:
            platform_patterns = URLPatterns.get_platform_patterns(self.platform.value)
            if not platform_patterns:
                return False
            
            # 提取URL（如果是分享文本）
            clean_url = URLPatterns.extract_url_from_text(url)
            
            # 检查模式匹配
            compiled_patterns = platform_patterns.compile_patterns()
            return any(pattern.search(clean_url) for pattern in compiled_patterns)
            
        except Exception as e:
            self.logger.error(f"URL验证失败 ({self.platform}): {e}")
            return False
    
    def extract_video_id(self, url: str) -> Optional[str]:
        """从URL中提取视频ID"""
        try:
            return URLPatterns.extract_video_id(url, self.platform.value)
        except Exception as e:
            self.logger.error(f"提取视频ID失败 ({self.platform}): {e}")
            return None
    
    @abstractmethod
    def get_metadata(self, url: str) -> Optional[VideoMetadata]:
        """获取视频元数据，子类必须实现"""
        pass
    
    @abstractmethod
    def download(
        self, 
        url: str, 
        options: DownloadOptions
    ) -> AudioDownloadResult:
        """下载音频，子类必须实现"""
        pass
    
    def _prepare_output_directory(self, options: DownloadOptions) -> Path:
        """准备输出目录"""
        output_dir = Path(options.output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        return output_dir
    
    def _validate_download_options(self, options: DownloadOptions) -> None:
        """验证下载选项"""
        if not options.output_dir:
            raise DownloadError("输出目录不能为空")
        
        if options.max_duration and options.max_duration <= 0:
            raise DownloadError("最大时长限制必须大于0")
    
    def _create_download_result(
        self,
        file_path: str,
        metadata: VideoMetadata,
        **extra_fields
    ) -> AudioDownloadResult:
        """创建下载结果对象"""
        return AudioDownloadResult(
            file_path=file_path,
            title=metadata.title,
            duration=metadata.duration,
            video_id=metadata.video_id,
            platform=self.platform.value,
            author=metadata.author,
            cover_url=metadata.thumbnail_url,
            raw_info={
                "description": metadata.description,
                "upload_time": metadata.upload_time,
                "view_count": metadata.view_count,
                "like_count": metadata.like_count,
                **extra_fields
            }
        )
    
    def _handle_download_error(self, error: Exception, url: str) -> None:
        """统一处理下载错误"""
        error_msg = f"{self.platform}下载失败: {str(error)}"
        self.logger.error(f"{error_msg} (URL: {url})", exc_info=True)
        raise DownloadError(error_msg)


class AdvancedDownloader(ImprovedDownloader):
    """高级下载器，支持更多功能"""
    
    def __init__(self, platform: PlatformType, cache_manager=None):
        super().__init__(platform)
        self.cache_manager = cache_manager
        
    def get_cached_metadata(self, url: str) -> Optional[VideoMetadata]:
        """获取缓存的元数据"""
        if not self.cache_manager:
            return None
            
        try:
            video_id = self.extract_video_id(url)
            if not video_id:
                return None
            
            cache_key = f"metadata:{self.platform.value}:{video_id}"
            cached_data = self.cache_manager.get(cache_key)
            
            if cached_data:
                return VideoMetadata(**cached_data)
                
        except Exception as e:
            self.logger.warning(f"获取缓存元数据失败: {e}")
            
        return None
    
    def cache_metadata(self, metadata: VideoMetadata, ttl: int = 3600) -> None:
        """缓存元数据"""
        if not self.cache_manager:
            return
            
        try:
            cache_key = f"metadata:{self.platform.value}:{metadata.video_id}"
            self.cache_manager.set(
                cache_key, 
                metadata.__dict__, 
                ttl=ttl
            )
        except Exception as e:
            self.logger.warning(f"缓存元数据失败: {e}")
    
    def get_metadata(self, url: str) -> Optional[VideoMetadata]:
        """优先从缓存获取元数据"""
        # 先尝试从缓存获取
        metadata = self.get_cached_metadata(url)
        if metadata:
            self.logger.info(f"使用缓存的元数据: {metadata.video_id}")
            return metadata
        
        # 缓存未命中，调用子类实现
        metadata = self._fetch_metadata(url)
        if metadata:
            self.cache_metadata(metadata)
            
        return metadata
    
    @abstractmethod
    def _fetch_metadata(self, url: str) -> Optional[VideoMetadata]:
        """从远程获取元数据，子类实现"""
        pass
    
    def download_with_retry(
        self, 
        url: str, 
        options: DownloadOptions,
        max_retries: int = 3
    ) -> AudioDownloadResult:
        """带重试的下载"""
        last_error = None
        
        for attempt in range(max_retries):
            try:
                self.logger.info(f"下载尝试 {attempt + 1}/{max_retries}")
                return self.download(url, options)
            except Exception as e:
                last_error = e
                if attempt < max_retries - 1:
                    self.logger.warning(f"下载失败，将重试: {e}")
                else:
                    self.logger.error(f"所有重试均失败: {e}")
        
        self._handle_download_error(last_error, url)


class DownloaderRegistry:
    """下载器注册表"""
    
    def __init__(self):
        self._downloaders: Dict[str, VideoDownloader] = {}
        
    def register(self, platform: str, downloader: VideoDownloader) -> None:
        """注册下载器"""
        self._downloaders[platform.lower()] = downloader
        logger.info(f"注册下载器: {platform}")
    
    def get(self, platform: str) -> Optional[VideoDownloader]:
        """获取下载器"""
        return self._downloaders.get(platform.lower())
    
    def get_supported_platforms(self) -> list[str]:
        """获取支持的平台列表"""
        return list(self._downloaders.keys())
    
    def unregister(self, platform: str) -> None:
        """注销下载器"""
        platform_key = platform.lower()
        if platform_key in self._downloaders:
            del self._downloaders[platform_key]
            logger.info(f"注销下载器: {platform}")


# 全局下载器注册表
downloader_registry = DownloaderRegistry()


def get_downloader(platform: str) -> Optional[VideoDownloader]:
    """获取指定平台的下载器"""
    return downloader_registry.get(platform)


def register_downloader(platform: str, downloader: VideoDownloader) -> None:
    """注册下载器的便捷函数"""
    downloader_registry.register(platform, downloader)