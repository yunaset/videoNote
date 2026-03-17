"""
笔记生成编排器
负责协调各个服务组件，实现业务流程编排
"""
import uuid
import logging
from typing import Optional, List, Union, Tuple
from pathlib import Path
from dataclasses import asdict

from app.core.interfaces import (
    VideoDownloader, TranscriptionProvider, GPTProvider, StatusTracker,
    DownloadOptions, BiliNoteException, DownloadError, TranscriptionError, GPTError
)
from app.core.config import get_settings
from app.models.notes_model import NoteResult
from app.enmus.task_status_enums import TaskStatus
from app.enmus.note_enums import DownloadQuality

logger = logging.getLogger(__name__)


class NoteOrchestrator:
    """
    笔记生成编排器
    负责协调下载、转录、生成等步骤
    """
    
    def __init__(
        self,
        downloader_factory: 'DownloaderFactory',
        transcription_provider: TranscriptionProvider,
        gpt_provider: GPTProvider,
        status_tracker: StatusTracker,
        config=None
    ):
        self.downloader_factory = downloader_factory
        self.transcription_provider = transcription_provider
        self.gpt_provider = gpt_provider
        self.status_tracker = status_tracker
        self.config = config or get_settings()
        self.logger = logger
        self._video_path = None
        self._video_img_urls = []
    
    async def generate_note(
        self,
        video_url: str,
        platform: str,
        quality: DownloadQuality = DownloadQuality.medium,
        task_id: Optional[str] = None,
        model_name: Optional[str] = None,
        provider_id: Optional[str] = None,
        **options
    ) -> Optional[NoteResult]:
        """
        主流程：生成笔记
        
        Args:
            video_url: 视频URL或分享文本
            platform: 平台名称
            quality: 下载质量
            task_id: 任务ID
            model_name: GPT模型名称
            provider_id: GPT提供者ID
            **options: 其他选项
            
        Returns:
            Optional[NoteResult]: 生成的笔记结果
        """
        if not task_id:
            task_id = str(uuid.uuid4())
        
        try:
            self.logger.info(f"开始生成笔记任务: {task_id}")
            
            # 1. 解析和验证URL
            self._update_status(task_id, TaskStatus.PARSING, "解析视频URL")
            downloader = self._get_downloader(platform)
            if not downloader.validate_url(video_url):
                raise DownloadError(f"不支持的视频URL: {video_url}")
            
            # 2. 下载音频/视频
            self._update_status(task_id, TaskStatus.DOWNLOADING, "下载媒体文件")
            download_result = await self._download_media(
                downloader, video_url, quality, task_id, **options
            )
            
            # 3. 转录音频
            self._update_status(task_id, TaskStatus.TRANSCRIBING, "转录音频内容")
            transcript = await self._transcribe_audio(
                download_result.file_path, task_id
            )
            
            # 4. 生成笔记
            self._update_status(task_id, TaskStatus.SUMMARIZING, "生成笔记内容") 
            note_content = await self._generate_note_content(
                transcript, model_name, provider_id, **options
            )
            
            # 5. 格式化和后处理
            self._update_status(task_id, TaskStatus.FORMATTING, "格式化笔记")
            formatted_note = await self._format_note(
                note_content, download_result, **options
            )
            
            # 6. 保存结果
            self._update_status(task_id, TaskStatus.SAVING, "保存笔记文件")
            note_result = self._create_note_result(
                formatted_note, download_result, transcript, task_id
            )
            
            self._update_status(task_id, TaskStatus.SUCCESS, "笔记生成完成")
            self.logger.info(f"笔记生成成功: {task_id}")
            
            return note_result
            
        except Exception as e:
            error_msg = f"生成笔记失败: {str(e)}"
            self.logger.error(f"任务 {task_id} 失败: {error_msg}", exc_info=True)
            self._update_status(task_id, TaskStatus.FAILED, error_msg)
            return None
    
    def _get_downloader(self, platform: str) -> VideoDownloader:
        """获取对应平台的下载器"""
        downloader = self.downloader_factory.get_downloader(platform)
        if not downloader:
            raise DownloadError(f"不支持的平台: {platform}")
        return downloader
    
    async def _download_media(
        self,
        downloader: VideoDownloader,
        video_url: str,
        quality: DownloadQuality,
        task_id: str,
        **options
    ) -> 'AudioDownloadResult':
        """下载媒体文件（音频和可选视频）"""
        try:
            # 判断是否需要视频
            need_video = options.get('screenshot', False) or options.get('video_understanding', False)
            need_thumbnail = options.get('screenshot', False)
            
            download_options = DownloadOptions(
                quality=quality,
                output_dir=self.config.note_output_dir,
                need_video=need_video,
                need_thumbnail=need_thumbnail,
            )
            
            # 如果需要视频，先下载视频再处理
            if need_video:
                # 下载视频并处理缩略图
                video_path = await self._download_video(downloader, video_url, task_id, **options)
                self._video_path = video_path
                
                # 生成视频缩略图（如果需要）
                if options.get('video_understanding', False) and options.get('grid_size'):
                    await self._generate_video_thumbnails(video_path, task_id, **options)
            
            # 下载音频
            result = downloader.download(video_url, download_options)
            
            if not result or not Path(result.file_path).exists():
                raise DownloadError("音频下载失败或文件不存在")
                
            return result
            
        except Exception as e:
            raise DownloadError(f"下载失败: {str(e)}")
    
    async def _download_video(self, downloader, video_url: str, task_id: str, **options) -> str:
        """下载视频文件"""
        try:
            self._update_status(task_id, TaskStatus.DOWNLOADING, "下载视频文件")
            # 这里需要downloader支持download_video方法
            video_path = downloader.download_video(video_url)
            self.logger.info(f"视频下载完成: {video_path}")
            return video_path
        except Exception as e:
            raise DownloadError(f"视频下载失败: {str(e)}")
    
    async def _generate_video_thumbnails(self, video_path: str, task_id: str, **options):
        """生成视频缩略图"""
        try:
            from app.utils.video_reader import VideoReader
            
            self._update_status(task_id, TaskStatus.DOWNLOADING, "生成视频缩略图")
            
            grid_size = options.get('grid_size', [3, 3])
            video_interval = options.get('video_interval', 0)
            
            video_reader = VideoReader(
                video_path=video_path,
                grid_size=tuple(grid_size),
                frame_interval=video_interval,
                unit_width=1280,
                unit_height=720,
                save_quality=90,
            )
            
            self._video_img_urls = video_reader.run()
            self.logger.info(f"视频缩略图生成完成: {len(self._video_img_urls)} 张")
            
        except Exception as e:
            self.logger.warning(f"视频缩略图生成失败: {e}")
            self._video_img_urls = []
    
    async def _transcribe_audio(
        self, 
        audio_path: str, 
        task_id: str
    ) -> str:
        """转录音频"""
        try:
            if not self.transcription_provider.is_available():
                raise TranscriptionError("转录服务不可用")
            
            transcript_result = self.transcription_provider.transcribe(
                audio_path, task_id=task_id
            )
            
            if not transcript_result or not transcript_result.full_text:
                raise TranscriptionError("转录结果为空")
                
            return transcript_result.full_text.strip()
            
        except Exception as e:
            raise TranscriptionError(f"转录失败: {str(e)}")
    
    async def _generate_note_content(
        self,
        transcript: str,
        model_name: str,
        provider_id: str,
        **options
    ) -> str:
        """生成笔记内容"""
        try:
            if not self.gpt_provider.is_available():
                raise GPTError("GPT服务不可用")
            
            # 构建提示词
            prompt_template = self._build_prompt_template(**options)
            
            # 准备GPT生成所需的数据
            gpt_options = {
                'video_img_urls': getattr(self, '_video_img_urls', []),
                'screenshot': options.get('screenshot', False),
                'link': options.get('link', False),
                'format': options.get('format', []),
                **options
            }
            
            note_content = self.gpt_provider.generate_note(
                transcript=transcript,
                prompt_template=prompt_template,
                model_name=model_name,
                provider_id=provider_id,
                **gpt_options
            )
            
            if not note_content:
                raise GPTError("生成的笔记内容为空")
                
            return note_content
            
        except Exception as e:
            raise GPTError(f"生成笔记失败: {str(e)}")
    
    async def _format_note(
        self,
        note_content: str,
        download_result: 'AudioDownloadResult',
        **options
    ) -> str:
        """格式化笔记"""
        from app.utils.note_helper import replace_content_markers
        from app.utils.video_helper import generate_screenshot
        import re
        from typing import List, Tuple
        
        formatted_content = note_content
        
        # 添加截图处理
        if options.get('screenshot', False) and hasattr(self, '_video_path') and self._video_path:
            try:
                formatted_content = self._insert_screenshots(formatted_content, self._video_path)
            except Exception as e:
                self.logger.warning(f"截图插入失败: {e}")
        
        # 添加链接处理
        if options.get('link', False):
            try:
                formatted_content = replace_content_markers(
                    formatted_content,
                    video_id=download_result.video_id,
                    platform=download_result.platform
                )
            except Exception as e:
                self.logger.warning(f"链接插入失败: {e}")
        
        return formatted_content
    
    def _insert_screenshots(self, markdown: str, video_path: str) -> str:
        """在markdown中插入截图"""
        from app.utils.video_helper import generate_screenshot
        from pathlib import Path
        
        matches = self._extract_screenshot_timestamps(markdown)
        for idx, (marker, ts) in enumerate(matches):
            try:
                img_path = generate_screenshot(
                    video_path, 
                    str(self.config.image_output_dir), 
                    ts, 
                    idx
                )
                filename = Path(img_path).name
                img_url = f"{self.config.image_base_url.rstrip('/')}/{filename}"
                markdown = markdown.replace(marker, f"![]({img_url})", 1)
            except Exception as e:
                self.logger.error(f"生成截图失败 (timestamp={ts}): {e}")
        return markdown
    
    @staticmethod
    def _extract_screenshot_timestamps(markdown: str) -> List[Tuple[str, int]]:
        """从markdown中提取截图时间戳"""
        import re
        pattern = r"(?:\*Screenshot-(\d{2}):(\d{2})|Screenshot-\[(\d{2}):(\d{2})\])"
        results = []
        for match in re.finditer(pattern, markdown):
            mm = match.group(1) or match.group(3)
            ss = match.group(2) or match.group(4)
            total_seconds = int(mm) * 60 + int(ss)
            results.append((match.group(0), total_seconds))
        return results
    
    def _build_prompt_template(self, **options) -> str:
        """构建提示词模板"""
        style = options.get('style', 'default')
        format_list = options.get('format', [])
        extras = options.get('extras', '')
        
        # TODO: 根据参数构建更复杂的提示词
        base_template = "请根据以下音频转录内容生成笔记:"
        
        if style:
            base_template += f"\n风格要求: {style}"
        
        if format_list:
            base_template += f"\n格式要求: {', '.join(format_list)}"
        
        if extras:
            base_template += f"\n补充要求: {extras}"
        
        return base_template
    
    def _create_note_result(
        self,
        note_content: str,
        download_result: 'AudioDownloadResult',
        transcript: str,
        task_id: str
    ) -> NoteResult:
        """创建笔记结果对象"""
        return NoteResult(
            task_id=task_id,
            title=download_result.title or "未知标题",
            markdown=note_content,
            audio_url=str(download_result.file_path),
            video_url=download_result.video_path,
            transcript=transcript,
            duration=download_result.duration,
            cover_url=download_result.cover_url,
            platform=download_result.platform,
            video_id=download_result.video_id,
        )
    
    def _update_status(
        self,
        task_id: str,
        status: TaskStatus,
        message: str = None,
        progress: int = None
    ):
        """更新任务状态"""
        try:
            self.status_tracker.update_status(
                task_id=task_id,
                status=status.value,
                progress=progress,
                message=message
            )
        except Exception as e:
            self.logger.error(f"更新状态失败: {e}")


class DownloaderFactory:
    """下载器工厂"""
    
    def __init__(self):
        self._downloaders = {}
    
    def register_downloader(self, platform: str, downloader: VideoDownloader):
        """注册下载器"""
        self._downloaders[platform.lower()] = downloader
    
    def get_downloader(self, platform: str) -> Optional[VideoDownloader]:
        """获取下载器"""
        return self._downloaders.get(platform.lower())
    
    def get_supported_platforms(self) -> List[str]:
        """获取支持的平台列表"""
        return list(self._downloaders.keys())


# 默认工厂实例
default_downloader_factory = DownloaderFactory()