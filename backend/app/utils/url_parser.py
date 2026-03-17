import re
from typing import Optional
import requests


def extract_video_id(url: str, platform: str) -> Optional[str]:
    """
    从视频链接中提取视频 ID

    :param url: 视频链接或分享文本
    :param platform: 平台名（bilibili / youtube / douyin / xiaohongshu）
    :return: 提取到的视频 ID 或 None
    """
    # 预处理：如果是分享文本，先提取URL
    if "http" in url and any(keyword in url for keyword in ["小红书", "抖音", "快手", "bilibili", "B站", "YouTube", "App"]):
        from app.validators.video_url_validator import extract_url_from_text
        extracted_url = extract_url_from_text(url)
        if extracted_url != url:
            url = extracted_url
    if platform == "bilibili":
        # 如果是短链接，则解析真实链接
        if "b23.tv" in url:
            resolved_url = resolve_bilibili_short_url(url)
            if resolved_url:
                url = resolved_url

        # 匹配 BV号（如 BV1vc411b7Wa）
        match = re.search(r"BV([0-9A-Za-z]+)", url)
        return f"BV{match.group(1)}" if match else None

    elif platform == "youtube":
        # 匹配 v=xxxxx 或 youtu.be/xxxxx，ID 长度通常为 11
        match = re.search(r"(?:v=|youtu\.be/)([0-9A-Za-z_-]{11})", url)
        return match.group(1) if match else None

    elif platform == "douyin":
        # 匹配 douyin.com/video/1234567890123456789
        match = re.search(r"/video/(\d+)", url)
        return match.group(1) if match else None

    elif platform == "xiaohongshu":
        # 匹配小红书不同格式的URL
        xhs_patterns = [
            r'https://www\.xiaohongshu\.com/explore/([a-zA-Z0-9]+)',
            r'https://www\.xiaohongshu\.com/discovery/item/([a-zA-Z0-9]+)',
            r'https://www\.xiaohongshu\.com/user/profile/[^/]+/([a-zA-Z0-9]+)',
            r'https?://xhslink\.com/[a-zA-Z]/([a-zA-Z0-9]+)',  # 匹配 http://xhslink.com/n/xxx 格式
            r'https?://xhslink\.com/([a-zA-Z0-9]+)',  # 匹配 http://xhslink.com/xxx 格式
        ]
        
        for pattern in xhs_patterns:
            match = re.search(pattern, url)
            if match:
                return match.group(1)
        return None

    return None


def resolve_bilibili_short_url(short_url: str) -> Optional[str]:
    """
    解析哔哩哔哩短链接以获取真实视频链接

    :param short_url: Bilibili短链接（如"https://b23.tv/xxxxxx"）
    :return: 真实的视频链接或None
    """
    try:
        response = requests.head(short_url, allow_redirects=True)
        return response.url
    except requests.RequestException as e:
        print(f"Error resolving short URL: {e}")
        return None
