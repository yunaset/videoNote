"""
核心接口定义
提供清晰的抽象接口，遵循依赖倒置原则
"""
from abc import ABC, abstractmethod
from typing import Optional, Dict, Any, List
from dataclasses import dataclass
from enum import Enum
from pathlib import Path

from app.models.audio_model import AudioDownloadResult
from app.enmus.note_enums import DownloadQuality


class PlatformType(str, Enum):
    """支持的平台类型"""
    BILIBILI = "bilibili"
    YOUTUBE = "youtube" 
    DOUYIN = "douyin"
    XIAOHONGSHU = "xiaohongshu"
    KUAISHOU = "kuaishou"
    LOCAL = "local"


@dataclass
class VideoMetadata:
    """视频元数据"""
    video_id: str
    title: str
    duration: int  # 秒
    author: str
    platform: str
    thumbnail_url: Optional[str] = None
    description: Optional[str] = None
    upload_time: Optional[str] = None
    view_count: Optional[int] = None
    like_count: Optional[int] = None


@dataclass
class DownloadOptions:
    """下载选项"""
    quality: DownloadQuality
    output_dir: Path
    need_video: bool = False
    need_thumbnail: bool = False
    max_duration: Optional[int] = None  # 最大时长限制（秒）
    
    
class VideoDownloader(ABC):
    """视频下载器抽象接口"""
    
    @property
    @abstractmethod
    def platform(self) -> PlatformType:
        """获取支持的平台类型"""
        pass
    
    @abstractmethod
    def validate_url(self, url: str) -> bool:
        """
        验证URL是否为该平台支持的格式
        
        Args:
            url: 视频URL或分享文本
            
        Returns:
            bool: 是否为有效URL
        """
        pass
    
    @abstractmethod
    def extract_video_id(self, url: str) -> Optional[str]:
        """
        从URL中提取视频ID
        
        Args:
            url: 视频URL或分享文本
            
        Returns:
            Optional[str]: 视频ID，失败返回None
        """
        pass
    
    @abstractmethod
    def get_metadata(self, url: str) -> Optional[VideoMetadata]:
        """
        获取视频元数据（不下载视频）
        
        Args:
            url: 视频URL或分享文本
            
        Returns:
            Optional[VideoMetadata]: 视频元数据，失败返回None
        """
        pass
    
    @abstractmethod
    def download(
        self, 
        url: str, 
        options: DownloadOptions
    ) -> AudioDownloadResult:
        """
        下载视频并提取音频
        
        Args:
            url: 视频URL或分享文本
            options: 下载选项
            
        Returns:
            AudioDownloadResult: 下载结果
            
        Raises:
            DownloadError: 下载失败时抛出
        """
        pass
    
    def cleanup(self, file_paths: List[str]) -> None:
        """
        清理临时文件
        
        Args:
            file_paths: 要清理的文件路径列表
        """
        for file_path in file_paths:
            try:
                Path(file_path).unlink(missing_ok=True)
            except Exception:
                pass  # 忽略清理错误


class TranscriptionProvider(ABC):
    """转录服务提供者抽象接口"""
    
    @property
    @abstractmethod
    def name(self) -> str:
        """获取转录器名称"""
        pass
    
    @property
    @abstractmethod
    def supported_formats(self) -> List[str]:
        """获取支持的音频格式"""
        pass
    
    @abstractmethod
    def is_available(self) -> bool:
        """检查转录服务是否可用"""
        pass
    
    @abstractmethod
    def transcribe(
        self, 
        audio_path: str, 
        language: Optional[str] = None,
        task_id: Optional[str] = None
    ) -> 'TranscriptResult':
        """
        转录音频文件
        
        Args:
            audio_path: 音频文件路径
            language: 指定语言（可选）
            task_id: 任务ID（用于进度跟踪）
            
        Returns:
            TranscriptResult: 转录结果
        """
        pass


class GPTProvider(ABC):
    """GPT服务提供者抽象接口"""
    
    @property 
    @abstractmethod
    def name(self) -> str:
        """获取GPT服务名称"""
        pass
    
    @abstractmethod
    def is_available(self) -> bool:
        """检查GPT服务是否可用"""
        pass
    
    @abstractmethod
    def generate_note(
        self,
        transcript: str,
        prompt_template: str,
        **kwargs
    ) -> str:
        """
        基于转录文本生成笔记
        
        Args:
            transcript: 转录文本
            prompt_template: 提示词模板
            **kwargs: 其他参数
            
        Returns:
            str: 生成的笔记内容
        """
        pass


class StatusTracker(ABC):
    """状态跟踪器抽象接口"""
    
    @abstractmethod
    def update_status(
        self, 
        task_id: str, 
        status: str, 
        progress: Optional[int] = None,
        message: Optional[str] = None
    ) -> None:
        """
        更新任务状态
        
        Args:
            task_id: 任务ID
            status: 状态
            progress: 进度百分比（0-100）
            message: 状态消息
        """
        pass
    
    @abstractmethod
    def get_status(self, task_id: str) -> Optional[Dict[str, Any]]:
        """
        获取任务状态
        
        Args:
            task_id: 任务ID
            
        Returns:
            Optional[Dict]: 状态信息，不存在返回None
        """
        pass


class CacheProvider(ABC):
    """缓存提供者抽象接口"""
    
    @abstractmethod
    def get(self, key: str) -> Optional[Any]:
        """获取缓存值"""
        pass
    
    @abstractmethod
    def set(self, key: str, value: Any, ttl: Optional[int] = None) -> None:
        """设置缓存值"""
        pass
    
    @abstractmethod
    def delete(self, key: str) -> bool:
        """删除缓存"""
        pass
    
    @abstractmethod
    def exists(self, key: str) -> bool:
        """检查缓存是否存在"""
        pass


# 异常定义
class BiliNoteException(Exception):
    """基础异常类"""
    
    def __init__(self, message: str, code: str = None, details: Dict = None):
        self.message = message
        self.code = code
        self.details = details or {}
        super().__init__(message)


class DownloadError(BiliNoteException):
    """下载错误"""
    pass


class TranscriptionError(BiliNoteException): 
    """转录错误"""
    pass


class GPTError(BiliNoteException):
    """GPT服务错误"""
    pass


class ConfigError(BiliNoteException):
    """配置错误"""
    pass