"""
URL模式管理测试
"""
import pytest

from app.constants.url_patterns import URLPatterns, PlatformPatterns


class TestURLPatterns:
    """URL模式测试类"""
    
    def test_platform_patterns_creation(self):
        """测试平台模式创建"""
        patterns = PlatformPatterns(
            name="test",
            patterns=["test_pattern"],
            extract_patterns=["extract_pattern"]
        )
        
        assert patterns.name == "test"
        assert patterns.patterns == ["test_pattern"]
        assert patterns.extract_patterns == ["extract_pattern"]
    
    def test_compile_patterns(self):
        """测试编译正则表达式"""
        patterns = URLPatterns.BILIBILI
        compiled = patterns.compile_patterns()
        
        assert len(compiled) > 0
        for pattern in compiled:
            assert hasattr(pattern, 'search')
    
    def test_get_platform_patterns(self):
        """测试获取平台模式"""
        bilibili_patterns = URLPatterns.get_platform_patterns("bilibili")
        assert bilibili_patterns is not None
        assert bilibili_patterns.name == "bilibili"
        
        invalid_patterns = URLPatterns.get_platform_patterns("invalid")
        assert invalid_patterns is None
    
    def test_bilibili_url_validation(self):
        """测试B站URL验证"""
        valid_urls = [
            "https://www.bilibili.com/video/BV1234567890",
            "https://bilibili.com/video/BV1234567890",
            "https://b23.tv/abc123"
        ]
        
        for url in valid_urls:
            assert URLPatterns.is_supported_url(url)
    
    def test_xiaohongshu_url_validation(self):
        """测试小红书URL验证"""
        valid_urls = [
            "https://www.xiaohongshu.com/explore/abc123",
            "https://xhslink.com/abc123",
            "https://www.xiaohongshu.com/discovery/item/abc123"
        ]
        
        for url in valid_urls:
            assert URLPatterns.is_supported_url(url)
    
    def test_extract_url_from_text(self):
        """测试从分享文本提取URL"""
        share_text = "分享一个视频 https://www.bilibili.com/video/BV1234567890 很不错"
        extracted = URLPatterns.extract_url_from_text(share_text)
        assert "bilibili.com" in extracted
    
    def test_extract_video_id(self):
        """测试提取视频ID"""
        # B站测试
        bilibili_url = "https://www.bilibili.com/video/BV1234567890"
        video_id = URLPatterns.extract_video_id(bilibili_url, "bilibili")
        assert video_id == "BV1234567890"
        
        # 小红书测试
        xhs_url = "https://www.xiaohongshu.com/explore/abc123def"
        xhs_id = URLPatterns.extract_video_id(xhs_url, "xiaohongshu")
        assert xhs_id == "abc123def"
    
    def test_complex_share_text(self):
        """测试复杂分享文本处理"""
        share_text = """
        29 谢胜子聊进阶发布了一篇小红书笔记，快来看吧！ 😆 7NERIxQ0KFQ 😆 
        http://xhslink.com/n/2ymDAMbHv1U 复制本条信息，打开【小红书】App查看精彩内容！
        """
        
        assert URLPatterns.is_supported_url(share_text)
        extracted = URLPatterns.extract_url_from_text(share_text)
        assert "xhslink.com" in extracted
    
    def test_unsupported_urls(self):
        """测试不支持的URL"""
        invalid_urls = [
            "https://example.com/video/123",
            "https://invalid-platform.com",
            "not a url at all"
        ]
        
        for url in invalid_urls:
            assert not URLPatterns.is_supported_url(url)


class TestPlatformSpecific:
    """平台特定测试"""
    
    @pytest.mark.parametrize("platform,urls", [
        ("bilibili", [
            "https://www.bilibili.com/video/BV1Hv411C7zh",
            "https://b23.tv/7vR1MQ3"
        ]),
        ("youtube", [
            "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
            "https://youtu.be/dQw4w9WgXcQ"
        ]),
        ("douyin", [
            "https://v.douyin.com/abc123/",
            "https://www.douyin.com/video/1234567890"
        ]),
        ("xiaohongshu", [
            "https://www.xiaohongshu.com/explore/abc123",
            "https://xhslink.com/abc123"
        ])
    ])
    def test_platform_url_recognition(self, platform, urls):
        """测试各平台URL识别"""
        for url in urls:
            assert URLPatterns.is_supported_url(url)
            extracted_id = URLPatterns.extract_video_id(url, platform)
            assert extracted_id is not None


if __name__ == "__main__":
    pytest.main([__file__])