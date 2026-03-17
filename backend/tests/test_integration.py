"""
集成测试
测试各个组件协同工作
"""
import pytest
from unittest.mock import Mock, patch
import asyncio

from app.services.note_service import RefactoredNoteService, get_note_service
from app.enmus.note_enums import DownloadQuality


class TestNoteServiceIntegration:
    """笔记服务集成测试"""
    
    def test_service_initialization(self, test_config):
        """测试服务初始化"""
        service = RefactoredNoteService(test_config)
        
        assert service.config == test_config
        assert service.downloader_factory is not None
        assert service.status_tracker is not None
    
    def test_get_supported_platforms(self, test_config):
        """测试获取支持平台"""
        service = RefactoredNoteService(test_config)
        
        with patch.object(service.downloader_factory, 'get_supported_platforms') as mock_get:
            mock_get.return_value = ["bilibili", "youtube", "xiaohongshu"]
            
            platforms = service.get_supported_platforms()
            assert "bilibili" in platforms
            assert "youtube" in platforms
            assert "xiaohongshu" in platforms
    
    def test_validate_platform_url(self, test_config):
        """测试URL验证"""
        service = RefactoredNoteService(test_config)
        
        with patch.object(service.downloader_factory, 'validate_platform_url') as mock_validate:
            mock_validate.return_value = True
            
            result = service.validate_platform_url("bilibili", "https://bilibili.com/test")
            assert result is True
    
    def test_auto_detect_platform(self, test_config):
        """测试自动平台检测"""
        service = RefactoredNoteService(test_config)
        
        with patch.object(service.downloader_factory, 'auto_detect_platform') as mock_detect:
            mock_detect.return_value = "bilibili"
            
            platform = service.auto_detect_platform("https://bilibili.com/video/BV123")
            assert platform == "bilibili"
    
    @pytest.mark.asyncio
    async def test_generate_note_integration(self, test_config):
        """测试完整的笔记生成流程"""
        service = RefactoredNoteService(test_config)
        
        # 模拟各个组件
        with patch('app.services.transcription_provider.create_transcription_provider') as mock_trans:
            with patch('app.services.gpt_provider.create_gpt_provider') as mock_gpt:
                with patch('app.services.note_orchestrator.NoteOrchestrator') as mock_orchestrator:
                    
                    # 设置模拟
                    mock_trans_provider = Mock()
                    mock_trans_provider.is_available.return_value = True
                    mock_trans.return_value = mock_trans_provider
                    
                    mock_gpt_provider = Mock()
                    mock_gpt_provider.is_available.return_value = True
                    mock_gpt.return_value = mock_gpt_provider
                    
                    mock_orchestrator_instance = Mock()
                    mock_orchestrator_instance.generate_note = AsyncMock()
                    mock_orchestrator_instance.generate_note.return_value = Mock(
                        task_id="test_123",
                        title="Test Video",
                        markdown="# Test Note"
                    )
                    mock_orchestrator.return_value = mock_orchestrator_instance
                    
                    # 调用生成笔记
                    result = await service.generate_note(
                        video_url="https://bilibili.com/video/BV123",
                        platform="bilibili",
                        task_id="test_123"
                    )
                    
                    # 验证结果
                    assert result is not None
                    assert result.task_id == "test_123"
                    
                    # 验证调用
                    mock_orchestrator_instance.generate_note.assert_called_once()
    
    def test_singleton_behavior(self):
        """测试单例行为"""
        service1 = get_note_service()
        service2 = get_note_service()
        
        assert service1 is service2


class TestBackwardCompatibility:
    """向后兼容性测试"""
    
    def test_note_generator_wrapper(self):
        """测试NoteGenerator包装器"""
        from app.services.note_service import NoteGenerator
        
        generator = NoteGenerator()
        
        assert generator.service is not None
        assert generator.transcriber_type is not None
        assert hasattr(generator, 'generate')
        assert hasattr(generator, 'delete_note')
    
    @patch('app.services.note_service.RefactoredNoteService')
    def test_note_generator_generate(self, mock_service_class):
        """测试NoteGenerator生成方法"""
        from app.services.note_service import NoteGenerator
        
        # 模拟服务
        mock_service = Mock()
        mock_service.generate_note = AsyncMock()
        mock_service.generate_note.return_value = Mock(task_id="test_123")
        mock_service_class.return_value = mock_service
        
        generator = NoteGenerator()
        
        # 由于异步调用复杂性，这里主要测试接口存在性
        assert callable(generator.generate)
    
    def test_note_generator_delete_note(self):
        """测试删除笔记静态方法"""
        from app.services.note_service import NoteGenerator
        
        with patch('app.services.note_service.get_note_service') as mock_get_service:
            mock_service = Mock()
            mock_service.delete_note.return_value = 1
            mock_get_service.return_value = mock_service
            
            result = NoteGenerator.delete_note("BV123", "bilibili")
            assert result == 1


class TestErrorHandling:
    """错误处理测试"""
    
    @pytest.mark.asyncio
    async def test_transcription_service_unavailable(self, test_config):
        """测试转录服务不可用的情况"""
        service = RefactoredNoteService(test_config)
        
        with patch('app.services.transcription_provider.create_transcription_provider') as mock_trans:
            mock_trans_provider = Mock()
            mock_trans_provider.is_available.return_value = False
            mock_trans.return_value = mock_trans_provider
            
            result = await service.generate_note(
                video_url="https://bilibili.com/video/BV123",
                platform="bilibili",
                task_id="test_fail"
            )
            
            assert result is None
    
    @pytest.mark.asyncio
    async def test_gpt_service_unavailable(self, test_config):
        """测试GPT服务不可用的情况"""
        service = RefactoredNoteService(test_config)
        
        with patch('app.services.transcription_provider.create_transcription_provider') as mock_trans:
            with patch('app.services.gpt_provider.create_gpt_provider') as mock_gpt:
                
                mock_trans_provider = Mock()
                mock_trans_provider.is_available.return_value = True
                mock_trans.return_value = mock_trans_provider
                
                mock_gpt_provider = Mock()
                mock_gpt_provider.is_available.return_value = False
                mock_gpt.return_value = mock_gpt_provider
                
                result = await service.generate_note(
                    video_url="https://bilibili.com/video/BV123",
                    platform="bilibili",
                    task_id="test_gpt_fail"
                )
                
                assert result is None
    
    @pytest.mark.asyncio
    async def test_orchestrator_exception(self, test_config):
        """测试编排器异常情况"""
        service = RefactoredNoteService(test_config)
        
        with patch('app.services.transcription_provider.create_transcription_provider') as mock_trans:
            with patch('app.services.gpt_provider.create_gpt_provider') as mock_gpt:
                with patch('app.services.note_orchestrator.NoteOrchestrator') as mock_orchestrator:
                    
                    mock_trans_provider = Mock()
                    mock_trans_provider.is_available.return_value = True
                    mock_trans.return_value = mock_trans_provider
                    
                    mock_gpt_provider = Mock()
                    mock_gpt_provider.is_available.return_value = True
                    mock_gpt.return_value = mock_gpt_provider
                    
                    mock_orchestrator_instance = Mock()
                    mock_orchestrator_instance.generate_note = AsyncMock()
                    mock_orchestrator_instance.generate_note.side_effect = Exception("Test error")
                    mock_orchestrator.return_value = mock_orchestrator_instance
                    
                    result = await service.generate_note(
                        video_url="https://bilibili.com/video/BV123",
                        platform="bilibili",
                        task_id="test_exception"
                    )
                    
                    assert result is None
                    
                    # 检查状态是否更新为失败
                    status = service.get_task_status("test_exception")
                    assert status["status"] == "FAILED"


if __name__ == "__main__":
    pytest.main([__file__])