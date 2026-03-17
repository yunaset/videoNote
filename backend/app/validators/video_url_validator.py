from pydantic import AnyUrl, validator, BaseModel, field_validator
import re
from urllib.parse import urlparse

SUPPORTED_PLATFORMS = {
    "bilibili": r"(https?://)?(www\.)?bilibili\.com/video/[a-zA-Z0-9]+",
    "youtube": r"(https?://)?(www\.)?(youtube\.com/watch\?v=|youtu\.be/)[\w\-]+",
    "douyin": [
        r"(https?://)?v\.douyin\.com/[a-zA-Z0-9/]+",
        r"(https?://)?(www\.)?douyin\.com/video/[0-9]+",
        r"(https?://)?(www\.)?iesdouyin\.com/share/video/[0-9]+",
        r"(https?://)?douyin\.com/aweme/v1/web/aweme/detail/"
    ],
    "kuaishou": [
        r"(https?://)?(www\.)?kuaishou\.com/short-video/[0-9]+",
        r"(https?://)?v\.kuaishou\.com/[a-zA-Z0-9]+"
    ],
    "xiaohongshu": [
        r"(https?://)?(www\.)?xiaohongshu\.com/explore/[a-zA-Z0-9]+",
        r"(https?://)?(www\.)?xiaohongshu\.com/discovery/item/[a-zA-Z0-9]+",
        r"(https?://)?(www\.)?xiaohongshu\.com/user/profile/[^/]+/[a-zA-Z0-9]+",
        r"(https?://)?xhslink\.com/[a-zA-Z]/[a-zA-Z0-9]+",  # 匹配 http://xhslink.com/n/xxx 格式
        r"(https?://)?xhslink\.com/[a-zA-Z0-9]+"  # 匹配 http://xhslink.com/xxx 格式
    ]
}


def extract_url_from_text(text: str) -> str:
    """从分享文本中提取各平台URL"""
    # 定义各平台的URL匹配模式
    platform_url_patterns = [
        # 小红书
        r'(https?://xhslink\.com/[a-zA-Z0-9/]+)',
        r'(https?://www\.xiaohongshu\.com/explore/[a-zA-Z0-9]+)',
        r'(https?://www\.xiaohongshu\.com/discovery/item/[a-zA-Z0-9]+)',
        r'(https?://www\.xiaohongshu\.com/user/profile/[^/]+/[a-zA-Z0-9]+)',
        
        # B站
        r'(https?://www\.bilibili\.com/video/[a-zA-Z0-9]+)',
        r'(https?://b23\.tv/[a-zA-Z0-9]+)',
        r'(https?://bilibili\.com/video/[a-zA-Z0-9]+)',
        
        # 抖音
        r'(https?://v\.douyin\.com/[a-zA-Z0-9/]+)',
        r'(https?://www\.douyin\.com/video/[0-9]+)',
        r'(https?://www\.iesdouyin\.com/share/video/[0-9]+)',
        
        # YouTube
        r'(https?://www\.youtube\.com/watch\?v=[a-zA-Z0-9_-]+)',
        r'(https?://youtu\.be/[a-zA-Z0-9_-]+)',
        r'(https?://youtube\.com/watch\?v=[a-zA-Z0-9_-]+)',
        
        # 快手
        r'(https?://www\.kuaishou\.com/short-video/[0-9]+)',
        r'(https?://v\.kuaishou\.com/[a-zA-Z0-9]+)',
        
        # 通用HTTP/HTTPS链接（作为备用）
        r'(https?://[^\s\u4e00-\u9fff]+)',
    ]
    
    for pattern in platform_url_patterns:
        match = re.search(pattern, text)
        if match:
            return match.group(1)
    
    return text  # 如果没找到URL，返回原文本


def is_supported_video_url(url: str) -> bool:
    # 预处理：如果是分享文本，提取其中的URL
    if "http" in url and any(keyword in url for keyword in ["小红书", "抖音", "快手", "bilibili", "B站", "YouTube", "App"]):
        extracted_url = extract_url_from_text(url)
        if extracted_url != url:
            url = extracted_url
    
    parsed = urlparse(url)

    # 检查是否为Bilibili的短链接
    if parsed.netloc == "b23.tv":
        return True

    # 小红书优先检查 - 支持更多格式
    if "xiaohongshu" in url or "xhslink" in url:
        return True

    for name, pattern in SUPPORTED_PLATFORMS.items():
        if isinstance(pattern, list):
            # 处理多个模式的平台（抖音、快手、小红书）
            for sub_pattern in pattern:
                if re.search(sub_pattern, url):  # 使用search而不是match
                    return True
        else:
            # 处理单个模式的平台（B站、YouTube）
            if re.match(pattern, url):
                return True
    
    return False


class VideoRequest(BaseModel):
    url: AnyUrl
    platform: str

    @field_validator("url")
    def validate_video_url(cls, v):
        if not is_supported_video_url(str(v)):
            raise ValueError("暂不支持该视频平台或链接格式无效")
        return v
