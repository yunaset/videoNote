"""
重构后的笔记服务
整合所有组件，提供统一的笔记生成入口
"""
import logging
from typing import Optional, List
from pathlib import Path

from app.core.config import get_settings
from app.services.note_orchestrator import NoteOrchestrator, DownloaderFactory
from app.services.downloader_factory import get_downloader_factory
from app.services.status_tracker import create_status_tracker
from app.services.gpt_provider import create_gpt_provider
from app.services.transcription_provider import create_transcription_provider
from app.models.notes_model import NoteResult
from app.enmus.note_enums import DownloadQuality

logger = logging.getLogger(__name__)


class RefactoredNoteService:
    """重构后的笔记服务"""
    
    def __init__(self, config=None):
        self.config = config or get_settings()
        self.logger = logger
        
        # 初始化各个组件
        self.downloader_factory = get_downloader_factory()
        self.status_tracker = create_status_tracker(self.config)
        
        self.logger.info("RefactoredNoteService初始化完成")
    
    async def generate_note(
        self,
        video_url: str,
        platform: str,
        quality: DownloadQuality = DownloadQuality.medium,
        task_id: Optional[str] = None,
        model_name: Optional[str] = None,
        provider_id: Optional[str] = None,
        link: bool = False,
        screenshot: bool = False,
        _format: Optional[List[str]] = None,
        style: Optional[str] = None,
        extras: Optional[str] = None,
        output_path: Optional[str] = None,
        video_understanding: bool = False,
        video_interval: int = 0,
        grid_size: Optional[List[int]] = None,
    ) -> Optional[NoteResult]:
        """
        生成笔记 - 使用新的架构
        """
        if not task_id:
            import uuid
            task_id = str(uuid.uuid4())
        
        try:
            self.logger.info(f"开始生成笔记 (refactored): {task_id}")
            
            # 创建服务提供者
            transcription_provider = create_transcription_provider(config=self.config)
            gpt_provider = create_gpt_provider(provider_id, model_name)
            
            # 验证服务可用性
            if not transcription_provider.is_available():
                raise Exception("转录服务不可用")
            
            if not gpt_provider.is_available():
                raise Exception("GPT服务不可用")
            
            # 创建编排器
            orchestrator = NoteOrchestrator(
                downloader_factory=self.downloader_factory,
                transcription_provider=transcription_provider,
                gpt_provider=gpt_provider,
                status_tracker=self.status_tracker,
                config=self.config
            )
            
            # 准备选项
            options = {
                'link': link,
                'screenshot': screenshot,
                'format': _format or [],
                'style': style,
                'extras': extras,
                'output_path': output_path,
                'video_understanding': video_understanding,
                'video_interval': video_interval,
                'grid_size': grid_size or [],
            }
            
            # 调用编排器生成笔记
            note_result = await orchestrator.generate_note(
                video_url=video_url,
                platform=platform,
                quality=quality,
                task_id=task_id,
                model_name=model_name,
                provider_id=provider_id,
                **options
            )
            
            if note_result:
                self.logger.info(f"笔记生成成功 (refactored): {task_id}")
            else:
                self.logger.error(f"笔记生成失败 (refactored): {task_id}")
            
            return note_result
            
        except Exception as e:
            self.logger.error(f"笔记生成异常 (refactored) {task_id}: {e}", exc_info=True)
            self.status_tracker.update_status(task_id, "FAILED", message=str(e))
            return None
    
    def delete_note(self, video_id: str, platform: str) -> int:
        """删除笔记记录"""
        from app.db.video_task_dao import delete_task_by_video
        
        try:
            self.logger.info(f"删除笔记记录: {video_id}@{platform}")
            return delete_task_by_video(video_id, platform)
        except Exception as e:
            self.logger.error(f"删除笔记记录失败: {e}")
            return 0
    
    def get_task_status(self, task_id: str) -> Optional[dict]:
        """获取任务状态"""
        return self.status_tracker.get_status(task_id)
    
    def get_supported_platforms(self) -> List[str]:
        """获取支持的平台列表"""
        return self.downloader_factory.get_supported_platforms()
    
    def validate_platform_url(self, platform: str, url: str) -> bool:
        """验证平台URL"""
        return self.downloader_factory.validate_platform_url(platform, url)
    
    def auto_detect_platform(self, url: str) -> Optional[str]:
        """自动检测URL平台"""
        return self.downloader_factory.auto_detect_platform(url)


# 全局服务实例
_note_service_instance = None


def get_note_service(config=None) -> RefactoredNoteService:
    """获取笔记服务实例（单例）"""
    global _note_service_instance
    
    if _note_service_instance is None:
        _note_service_instance = RefactoredNoteService(config)
    
    return _note_service_instance


# 为了向后兼容，保留原有的接口
class NoteGenerator:
    """向后兼容的NoteGenerator包装器"""
    
    def __init__(self):
        self.service = get_note_service()
        self.logger = logger
        
        # 保持与原接口一致的属性
        self.model_size = "base"
        self.device = None
        self.transcriber_type = get_settings().transcriber_type.value
        self.video_path = None
        self.video_img_urls = []
        
        logger.info("NoteGenerator (兼容模式) 初始化完成")
    
    def generate(self, *args, **kwargs) -> Optional[NoteResult]:
        """生成笔记（兼容接口）"""
        import asyncio
        
        try:
            # 如果在事件循环中，直接调用
            loop = asyncio.get_event_loop()
            if loop.is_running():
                # 创建新任务
                return asyncio.create_task(self.service.generate_note(*args, **kwargs))
            else:
                # 创建新循环
                return asyncio.run(self.service.generate_note(*args, **kwargs))
        except RuntimeError:
            # 没有事件循环，创建新的
            return asyncio.run(self.service.generate_note(*args, **kwargs))
        except Exception as e:
            self.logger.error(f"兼容接口调用失败: {e}")
            return None
    
    @staticmethod
    def delete_note(video_id: str, platform: str) -> int:
        """删除笔记（兼容接口）"""
        service = get_note_service()
        return service.delete_note(video_id, platform)