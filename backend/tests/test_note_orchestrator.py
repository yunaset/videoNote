"""
笔记编排器测试
"""
import pytest
from unittest.mock import Mock, patch, AsyncMock
import tempfile
from pathlib import Path

from app.services.note_orchestrator import NoteOrchestrator
from app.core.interfaces import VideoDownloader, TranscriptionProvider, GPTProvider, StatusTracker
from app.models.notes_model import NoteResult
from app.models.audio_model import AudioDownloadResult
from app.models.transcriber_model import TranscriptResult, TranscriptSegment
from app.enmus.note_enums import DownloadQuality
from app.enmus.task_status_enums import TaskStatus


class MockDownloaderFactory:
    """模拟下载器工厂"""
    
    def __init__(self):
        self.mock_downloader = Mock(spec=VideoDownloader)
        self.mock_downloader.validate_url.return_value = True
        
        # 模拟下载结果
        self.mock_downloader.download.return_value = AudioDownloadResult(
            file_path="/tmp/test_audio.mp3",
            title="Test Video",
            duration=300,
            video_id="test_123",
            platform="bilibili",
            author="Test Author",
            cover_url="https://example.com/cover.jpg",
            raw_info={"tags": ["test"]}
        )
    
    def get_downloader(self, platform: str):
        return self.mock_downloader


class MockTranscriptionProvider:
    """模拟转录提供者"""
    
    def __init__(self):
        self.is_available_result = True
    
    def is_available(self):
        return self.is_available_result
    
    def transcribe(self, audio_path: str, language=None, task_id=None):
        return TranscriptResult(
            language="zh",
            full_text="这是测试转录文本",
            segments=[
                TranscriptSegment(
                    start=0.0,
                    end=5.0,
                    text="这是测试转录文本"
                )
            ]
        )


class MockGPTProvider:
    """模拟GPT提供者"""
    
    def __init__(self):
        self.is_available_result = True
    
    def is_available(self):
        return self.is_available_result
    
    def generate_note(self, transcript: str, prompt_template: str, **kwargs):
        return "# 测试笔记\n\n这是生成的测试笔记内容"


class MockStatusTracker:
    """模拟状态跟踪器"""
    
    def __init__(self):
        self.statuses = {}
    
    def update_status(self, task_id: str, status: str, progress=None, message=None):
        self.statuses[task_id] = {
            "status": status,
            "progress": progress,
            "message": message
        }
    
    def get_status(self, task_id: str):
        return self.statuses.get(task_id)


class TestNoteOrchestrator:
    """笔记编排器测试"""
    
    def create_orchestrator(self):
        """创建测试用的编排器"""
        downloader_factory = MockDownloaderFactory()
        transcription_provider = MockTranscriptionProvider()
        gpt_provider = MockGPTProvider()
        status_tracker = MockStatusTracker()
        
        return NoteOrchestrator(
            downloader_factory=downloader_factory,
            transcription_provider=transcription_provider,
            gpt_provider=gpt_provider,
            status_tracker=status_tracker
        )
    
    @pytest.mark.asyncio
    async def test_generate_note_success(self):
        """测试成功生成笔记"""
        orchestrator = self.create_orchestrator()
        
        result = await orchestrator.generate_note(
            video_url="https://bilibili.com/video/BV123",
            platform="bilibili",
            task_id="test_task_123"
        )
        
        assert result is not None
        assert isinstance(result, NoteResult)
        assert result.task_id == "test_task_123"
        assert result.title == "Test Video"
        assert "测试笔记" in result.markdown
    
    @pytest.mark.asyncio
    async def test_generate_note_with_options(self):
        """测试带选项生成笔记"""
        orchestrator = self.create_orchestrator()
        
        result = await orchestrator.generate_note(
            video_url="https://bilibili.com/video/BV123",
            platform="bilibili",
            task_id="test_task_456",
            model_name="gpt-4",
            provider_id="openai",
            link=True,
            screenshot=True,
            style="detailed"
        )
        
        assert result is not None
        assert result.task_id == "test_task_456"
    
    @pytest.mark.asyncio
    async def test_generate_note_invalid_url(self):
        """测试无效URL"""
        orchestrator = self.create_orchestrator()
        
        # 模拟URL验证失败
        orchestrator.downloader_factory.mock_downloader.validate_url.return_value = False
        
        result = await orchestrator.generate_note(
            video_url="https://invalid-url.com",
            platform="bilibili",
            task_id="test_task_789"
        )
        
        assert result is None
        
        # 检查状态更新
        status = orchestrator.status_tracker.get_status("test_task_789")
        assert status["status"] == TaskStatus.FAILED.value
    
    @pytest.mark.asyncio
    async def test_generate_note_transcription_unavailable(self):
        """测试转录服务不可用"""
        orchestrator = self.create_orchestrator()
        
        # 模拟转录服务不可用
        orchestrator.transcription_provider.is_available_result = False
        
        result = await orchestrator.generate_note(
            video_url="https://bilibili.com/video/BV123",
            platform="bilibili",
            task_id="test_task_unavailable"
        )
        
        assert result is None
    
    @pytest.mark.asyncio
    async def test_generate_note_gpt_unavailable(self):
        """测试GPT服务不可用"""
        orchestrator = self.create_orchestrator()
        
        # 模拟GPT服务不可用
        orchestrator.gpt_provider.is_available_result = False
        
        result = await orchestrator.generate_note(
            video_url="https://bilibili.com/video/BV123",
            platform="bilibili",
            task_id="test_task_gpt_unavailable"
        )
        
        assert result is None
    
    def test_get_downloader(self):
        """测试获取下载器"""
        orchestrator = self.create_orchestrator()
        
        downloader = orchestrator._get_downloader("bilibili")
        assert downloader is not None
        
        # 测试不支持的平台
        orchestrator.downloader_factory.get_downloader = Mock(return_value=None)
        
        with pytest.raises(Exception) as exc_info:
            orchestrator._get_downloader("unsupported")
        assert "不支持的平台" in str(exc_info.value)
    
    def test_build_prompt_template(self):
        """测试构建提示词模板"""
        orchestrator = self.create_orchestrator()
        
        template = orchestrator._build_prompt_template(
            style="detailed",
            format=["markdown", "bullet"],
            extras="请添加总结"
        )
        
        assert "根据以下音频转录内容生成笔记" in template
        assert "详细" in template or "detailed" in template
        assert "markdown" in template
        assert "总结" in template
    
    @pytest.mark.asyncio
    async def test_transcribe_audio_success(self):
        """测试音频转录成功"""
        orchestrator = self.create_orchestrator()
        
        with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as temp_file:
            temp_file.write(b"fake audio data")
            temp_audio_path = temp_file.name
        
        try:
            result = await orchestrator._transcribe_audio(
                temp_audio_path, 
                "test_task"
            )
            
            assert result is not None
            assert result.full_text == "这是测试转录文本"
            assert len(result.segments) == 1
        finally:
            Path(temp_audio_path).unlink(missing_ok=True)
    
    @pytest.mark.asyncio
    async def test_generate_note_content_success(self):
        """测试生成笔记内容成功"""
        orchestrator = self.create_orchestrator()
        
        content = await orchestrator._generate_note_content(
            transcript="测试转录文本",
            model_name="gpt-3.5-turbo",
            provider_id="openai"
        )
        
        assert content is not None
        assert "测试笔记" in content
    
    def test_create_note_result(self):
        """测试创建笔记结果"""
        orchestrator = self.create_orchestrator()
        
        download_result = AudioDownloadResult(
            file_path="/tmp/test_audio.mp3",
            title="Test Video",
            duration=300,
            video_id="test_123",
            platform="bilibili",
            author="Test Author",
            cover_url="https://example.com/cover.jpg",
            raw_info={"tags": ["test"]}
        )
        
        note_result = orchestrator._create_note_result(
            note_content="# 测试笔记",
            download_result=download_result,
            transcript="测试转录文本",
            task_id="test_task"
        )
        
        assert note_result.task_id == "test_task"
        assert note_result.title == "Test Video"
        assert note_result.markdown == "# 测试笔记"
        assert note_result.transcript == "测试转录文本"
        assert note_result.platform == "bilibili"
    
    def test_update_status(self):
        """测试状态更新"""
        orchestrator = self.create_orchestrator()
        
        orchestrator._update_status(
            "test_task",
            TaskStatus.DOWNLOADING,
            "开始下载",
            50
        )
        
        status = orchestrator.status_tracker.get_status("test_task")
        assert status["status"] == TaskStatus.DOWNLOADING.value
        assert status["message"] == "开始下载"
        assert status["progress"] == 50


if __name__ == "__main__":
    pytest.main([__file__])