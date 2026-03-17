"""
Pytest配置文件
设置测试环境和公共夹具
"""
import pytest
import tempfile
import shutil
from pathlib import Path

from app.core.config import TestSettings, reload_settings


@pytest.fixture(scope="session", autouse=True)
def setup_test_environment():
    """设置测试环境"""
    import os
    os.environ["ENVIRONMENT"] = "testing"
    
    # 重新加载配置以使用测试环境
    reload_settings()
    
    yield
    
    # 清理
    if "ENVIRONMENT" in os.environ:
        del os.environ["ENVIRONMENT"]


@pytest.fixture
def temp_dir():
    """创建临时目录"""
    temp_path = Path(tempfile.mkdtemp())
    yield temp_path
    
    # 清理
    try:
        shutil.rmtree(temp_path)
    except Exception:
        pass


@pytest.fixture
def test_config(temp_dir):
    """创建测试配置"""
    config = TestSettings(
        note_output_dir=temp_dir / "notes",
        upload_dir=temp_dir / "uploads",
        log_dir=temp_dir / "logs",
        image_output_dir=temp_dir / "images"
    )
    return config


@pytest.fixture
def mock_audio_file(temp_dir):
    """创建模拟音频文件"""
    audio_file = temp_dir / "test_audio.mp3"
    audio_file.write_bytes(b"fake audio data")
    yield str(audio_file)
    
    # 文件会随temp_dir一起清理


@pytest.fixture
def sample_urls():
    """样例URL数据"""
    return {
        "bilibili": [
            "https://www.bilibili.com/video/BV1Hv411C7zh",
            "https://b23.tv/7vR1MQ3"
        ],
        "xiaohongshu": [
            "https://www.xiaohongshu.com/explore/abc123def",
            "https://xhslink.com/abc123"
        ],
        "youtube": [
            "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
            "https://youtu.be/dQw4w9WgXcQ"
        ],
        "share_text": """
        29 谢胜子聊进阶发布了一篇小红书笔记，快来看吧！ 😆 7NERIxQ0KFQ 😆 
        http://xhslink.com/n/2ymDAMbHv1U 复制本条信息，打开【小红书】App查看精彩内容！
        """
    }


@pytest.fixture
def sample_transcript_data():
    """样例转录数据"""
    from app.models.transcriber_model import TranscriptResult, TranscriptSegment
    
    segments = [
        TranscriptSegment(start=0.0, end=5.0, text="欢迎来到这个视频"),
        TranscriptSegment(start=5.0, end=10.0, text="今天我们要讲的是"),
        TranscriptSegment(start=10.0, end=15.0, text="如何使用新功能")
    ]
    
    return TranscriptResult(
        language="zh",
        full_text="欢迎来到这个视频今天我们要讲的是如何使用新功能",
        segments=segments
    )


@pytest.fixture
def sample_download_result():
    """样例下载结果"""
    from app.models.audio_model import AudioDownloadResult
    
    return AudioDownloadResult(
        file_path="/tmp/test_video.mp3",
        title="测试视频标题",
        duration=900,
        video_id="BV1234567890",
        platform="bilibili",
        author="测试作者",
        cover_url="https://example.com/cover.jpg",
        video_path="/tmp/test_video.mp4",
        raw_info={
            "tags": ["测试", "教程"],
            "description": "这是一个测试视频",
            "view_count": 1000,
            "like_count": 100
        }
    )


# 配置pytest插件
pytest_plugins = []