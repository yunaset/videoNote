"""
统一的URL模式定义
消除代码重复，提供一致的URL匹配规则
"""
import re
from typing import Dict, List, Pattern
from dataclasses import dataclass


@dataclass(frozen=True)
class PlatformPatterns:
    """平台URL模式定义"""
    name: str
    patterns: List[str]
    extract_patterns: List[str]  # 用于提取视频ID的模式
    
    def compile_patterns(self) -> List[Pattern]:
        """编译正则表达式模式"""
        return [re.compile(pattern) for pattern in self.patterns]
    
    def compile_extract_patterns(self) -> List[Pattern]:
        """编译提取ID的正则表达式模式"""
        return [re.compile(pattern) for pattern in self.extract_patterns]


class URLPatterns:
    """统一的URL模式管理器"""
    
    # 小红书URL模式
    XIAOHONGSHU = PlatformPatterns(
        name="xiaohongshu",
        patterns=[
            r'https?://xhslink\.com/[a-zA-Z0-9/]+',
            r'https?://www\.xiaohongshu\.com/explore/[a-zA-Z0-9]+',
            r'https?://www\.xiaohongshu\.com/discovery/item/[a-zA-Z0-9]+',
            r'https?://www\.xiaohongshu\.com/user/profile/[^/]+/[a-zA-Z0-9]+',
        ],
        extract_patterns=[
            r'https://www\.xiaohongshu\.com/explore/([a-zA-Z0-9]+)',
            r'https://www\.xiaohongshu\.com/discovery/item/([a-zA-Z0-9]+)',
            r'https://www\.xiaohongshu\.com/user/profile/[^/]+/([a-zA-Z0-9]+)',
            r'https?://xhslink\.com/[a-zA-Z]/([a-zA-Z0-9]+)',
            r'https?://xhslink\.com/([a-zA-Z0-9]+)',
        ]
    )
    
    # B站URL模式
    BILIBILI = PlatformPatterns(
        name="bilibili",
        patterns=[
            r'https?://www\.bilibili\.com/video/[a-zA-Z0-9]+',
            r'https?://bilibili\.com/video/[a-zA-Z0-9]+',
            r'https?://b23\.tv/[a-zA-Z0-9]+',
        ],
        extract_patterns=[
            r'(?:bilibili\.com/video/|b23\.tv/)([a-zA-Z0-9]+)',
            r'BV([0-9A-Za-z]+)',
        ]
    )
    
    # 抖音URL模式
    DOUYIN = PlatformPatterns(
        name="douyin",
        patterns=[
            r'https?://v\.douyin\.com/[a-zA-Z0-9/]+',
            r'https?://www\.douyin\.com/video/[0-9]+',
            r'https?://www\.iesdouyin\.com/share/video/[0-9]+',
        ],
        extract_patterns=[
            r'/video/(\d+)',
            r'aweme_id=(\d+)',
        ]
    )
    
    # YouTube URL模式
    YOUTUBE = PlatformPatterns(
        name="youtube",
        patterns=[
            r'https?://www\.youtube\.com/watch\?v=[a-zA-Z0-9_-]+',
            r'https?://youtu\.be/[a-zA-Z0-9_-]+',
            r'https?://youtube\.com/watch\?v=[a-zA-Z0-9_-]+',
        ],
        extract_patterns=[
            r'(?:v=|youtu\.be/)([0-9A-Za-z_-]{11})',
        ]
    )
    
    # 快手URL模式
    KUAISHOU = PlatformPatterns(
        name="kuaishou",
        patterns=[
            r'https?://www\.kuaishou\.com/short-video/[0-9]+',
            r'https?://v\.kuaishou\.com/[a-zA-Z0-9]+',
        ],
        extract_patterns=[
            r'/short-video/([0-9]+)',
            r'v\.kuaishou\.com/([a-zA-Z0-9]+)',
        ]
    )
    
    # 所有平台模式
    ALL_PLATFORMS = [XIAOHONGSHU, BILIBILI, DOUYIN, YOUTUBE, KUAISHOU]
    
    # 通用分享文本提取模式
    SHARE_TEXT_PATTERNS = [
        # 小红书
        *XIAOHONGSHU.patterns,
        # B站
        *BILIBILI.patterns,
        # 抖音
        *DOUYIN.patterns,
        # YouTube
        *YOUTUBE.patterns,
        # 快手
        *KUAISHOU.patterns,
        # 通用HTTP/HTTPS链接（作为备用）
        r'https?://[^\s\u4e00-\u9fff]+',
    ]
    
    @classmethod
    def get_platform_patterns(cls, platform_name: str) -> PlatformPatterns:
        """根据平台名获取对应的URL模式"""
        platform_map = {
            "xiaohongshu": cls.XIAOHONGSHU,
            "bilibili": cls.BILIBILI,
            "douyin": cls.DOUYIN,
            "youtube": cls.YOUTUBE,
            "kuaishou": cls.KUAISHOU,
        }
        return platform_map.get(platform_name.lower())
    
    @classmethod
    def extract_url_from_text(cls, text: str) -> str:
        """从分享文本中提取URL"""
        for pattern in cls.SHARE_TEXT_PATTERNS:
            match = re.search(pattern, text)
            if match:
                return match.group(0) if '(' not in pattern else match.group(1)
        return text
    
    @classmethod
    def is_supported_url(cls, url: str) -> bool:
        """检查URL是否为支持的平台"""
        # 预处理：如果是分享文本，提取其中的URL
        if ("http" in url and 
            any(keyword in url for keyword in ["小红书", "抖音", "快手", "bilibili", "B站", "YouTube", "App"])):
            url = cls.extract_url_from_text(url)
        
        # 检查B站短链接
        if "b23.tv" in url:
            return True
        
        # 检查各平台模式
        for platform in cls.ALL_PLATFORMS:
            for pattern in platform.patterns:
                if re.search(pattern, url):
                    return True
                    
        # 特殊检查：关键词匹配
        if any(keyword in url for keyword in ["xiaohongshu", "xhslink", "douyin", "kuaishou"]):
            return True
            
        return False
    
    @classmethod
    def extract_video_id(cls, url: str, platform: str) -> str:
        """从URL中提取视频ID"""
        platform_patterns = cls.get_platform_patterns(platform)
        if not platform_patterns:
            return None
            
        # 预处理分享文本
        if ("http" in url and 
            any(keyword in url for keyword in ["小红书", "抖音", "快手", "bilibili", "B站", "YouTube", "App"])):
            url = cls.extract_url_from_text(url)
        
        # B站特殊处理：解析短链接
        if platform == "bilibili" and "b23.tv" in url:
            try:
                import requests
                response = requests.head(url, allow_redirects=True, timeout=10)
                url = response.url
            except Exception:
                pass
        
        # 使用提取模式
        for pattern in platform_patterns.extract_patterns:
            match = re.search(pattern, url)
            if match:
                video_id = match.group(1)
                # B站BV号需要加前缀
                if platform == "bilibili" and video_id and not video_id.startswith("BV"):
                    return f"BV{video_id}"
                return video_id
                
        return None


# 向后兼容的常量定义
SUPPORTED_PLATFORMS = {
    platform.name: platform.patterns 
    for platform in URLPatterns.ALL_PLATFORMS
}