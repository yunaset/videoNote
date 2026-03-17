"""
工具函数模块
"""
import re
from typing import List
from urllib.parse import urlparse


def extract_urls_from_text(text: str) -> List[str]:
    """从文本中提取小红书链接"""
    url_patterns = [
        r'https://www\.xiaohongshu\.com/explore/[a-zA-Z0-9]+(?:\?[^\\s]*)?',
        r'https://www\.xiaohongshu\.com/discovery/item/[a-zA-Z0-9]+(?:\?[^\\s]*)?',
        r'https://www\.xiaohongshu\.com/user/profile/[^/]+/[a-zA-Z0-9]+(?:\?[^\\s]*)?',
        r'https://xhslink\.com/[a-zA-Z0-9]+',
    ]
    
    urls = []
    for pattern in url_patterns:
        matches = re.findall(pattern, text)
        urls.extend(matches)
    
    return list(set(urls))  # 去重


def is_valid_xhs_url(url: str) -> bool:
    """验证是否为有效的小红书链接"""
    try:
        parsed = urlparse(url)
        if parsed.netloc in ['www.xiaohongshu.com', 'xhslink.com']:
            return True
    except:
        pass
    return False


def clean_text(text: str) -> str:
    """清理文本，移除特殊字符"""
    # 移除emoji和特殊符号
    text = re.sub(r'[^\w\s\u4e00-\u9fff\u3400-\u4dbf\u20000-\u2a6df\u2a700-\u2b73f\u2b740-\u2b81f\u2b820-\u2ceaf]', '', text)
    # 移除多余空格
    text = re.sub(r'\s+', ' ', text)
    return text.strip()


def format_file_size(size_bytes: int) -> str:
    """格式化文件大小"""
    if size_bytes == 0:
        return "0 B"
    
    size_names = ["B", "KB", "MB", "GB"]
    i = 0
    while size_bytes >= 1024 and i < len(size_names) - 1:
        size_bytes /= 1024.0
        i += 1
    
    return f"{size_bytes:.1f} {size_names[i]}"


def validate_filename(filename: str) -> str:
    """验证并修正文件名"""
    # 移除非法字符
    filename = re.sub(r'[<>:"/\\|?*]', '_', filename)
    # 移除控制字符
    filename = re.sub(r'[\x00-\x1f\x7f]', '', filename)
    # 限制长度
    if len(filename) > 200:
        name, ext = filename.rsplit('.', 1) if '.' in filename else (filename, '')
        filename = name[:200-len(ext)-1] + ('.' + ext if ext else '')
    
    return filename.strip()