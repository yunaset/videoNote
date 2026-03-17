"""
改进的抖音下载器，基于成功的开源项目实现
参考: https://github.com/jiji262/douyin-downloader
"""
import datetime
import json
import os
import re
import time
import random
import string
from typing import Union, Optional
from urllib.parse import quote, urlencode

import httpx
import requests
from pydantic import BaseModel

from app.downloaders.base import Downloader
from app.enmus.note_enums import DownloadQuality
from app.models.audio_model import AudioDownloadResult
from app.services.cookie_manager import CookieConfigManager
from app.utils.path_helper import get_data_dir
from dotenv import load_dotenv

load_dotenv()
DOUYIN_DOMAIN = "https://www.douyin.com"

cfm = CookieConfigManager()


def get_timestamp(unit: str = "milli"):
    """获取当前时间戳"""
    now = datetime.datetime.utcnow() - datetime.datetime(1970, 1, 1)
    if unit == "milli":
        return int(now.total_seconds() * 1000)
    elif unit == "sec":
        return int(now.total_seconds())
    elif unit == "min":
        return int(now.total_seconds() / 60)
    else:
        raise ValueError("Unsupported time unit")


class DouyinImprovedConfig:
    """改进的抖音配置，基于成功的开源项目"""
    
    # 更完整的请求头配置
    HEADERS = {
        "Accept": "application/json, text/plain, */*",
        "Accept-Encoding": "gzip, deflate, br, zstd",
        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8,en-GB;q=0.7,en-US;q=0.6",
        "Cache-Control": "no-cache",
        "Connection": "keep-alive",
        "Host": "www.douyin.com",
        "Origin": "https://www.douyin.com",
        "Pragma": "no-cache",
        "Referer": "https://www.douyin.com/",
        "Sec-Fetch-Dest": "empty",
        "Sec-Fetch-Mode": "cors",
        "Sec-Fetch-Site": "same-origin",
        "Sec-Ch-Ua": '"Google Chrome";v="120", "Chromium";v="120", "Not_A Brand";v="99"',
        "Sec-Ch-Ua-Mobile": "?0",
        "Sec-Ch-Ua-Platform": '"macOS"',
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "X-Requested-With": "XMLHttpRequest",
        "Cookie": None
    }

    # API端点配置
    ENDPOINTS = {
        "POST_DETAIL": "/aweme/v1/web/aweme/detail/",
        "USER_POST": "/aweme/v1/web/aweme/post/",
        "USER_FAVORITE": "/aweme/v1/web/aweme/favorite/",
    }


class ImprovedRequestModel(BaseModel):
    """改进的请求参数模型"""
    device_platform: str = "webapp"
    aid: str = "6383"
    channel: str = "channel_pc_web"
    pc_client_type: int = 1
    version_code: str = "290100"
    version_name: str = "29.1.0"
    cookie_enabled: str = "true"
    screen_width: int = 1920
    screen_height: int = 1080
    browser_language: str = "zh-CN"
    browser_platform: str = "MacIntel"
    browser_name: str = "Chrome"
    browser_version: str = "120.0.0.0"
    browser_online: str = "true"
    engine_name: str = "Blink"
    engine_version: str = "120.0.0.0"
    os_name: str = "Mac OS"
    os_version: str = "10.15.7"
    cpu_core_num: int = 8
    device_memory: int = 8
    platform: str = "PC"
    downlink: str = "10"
    effective_type: str = "4g"
    round_trip_time: str = "0"
    msToken: str = None
    # 新增参数
    webcast_language: str = "zh"
    is_page_visible: str = "true"
    focus_state: str = "true"


class DouyinImprovedDownloader(Downloader):
    """改进的抖音下载器"""
    
    def __init__(self, cookie=None):
        super().__init__()
        self.headers_config = DouyinImprovedConfig.HEADERS.copy()
        self.headers_config["Cookie"] = cfm.get('douyin') or cookie
        self.session = requests.Session()
        self.session.headers.update(self.headers_config)
        
    def extract_video_id(self, url: str) -> str:
        """提取视频ID，支持多种URL格式"""
        # 预处理：如果是分享文本，先提取URL
        if "http" in url and ("抖音" in url or "App" in url):
            from app.validators.video_url_validator import extract_url_from_text
            extracted_url = extract_url_from_text(url)
            if extracted_url != url:
                url = extracted_url
                
        # 查找URL
        url_pattern = r'http[s]?://(?:[a-zA-Z]|[0-9]|[$-_@.&+]|[!*\(\),]|(?:%[0-9a-fA-F][0-9a-fA-F]))+'
        video_urls = re.findall(url_pattern, url)
        
        if video_urls:
            video_url = video_urls[0]
            try:
                # 解析短链接
                response = self.session.head(video_url, allow_redirects=True, timeout=10)
                resolved_url = response.url
                print(f"短链接解析: {video_url} -> {resolved_url}")
                
                if "/video/" in resolved_url or "aweme_id=" in resolved_url:
                    url = resolved_url
            except Exception as e:
                print(f"短链接解析失败: {e}")
        
        # 扩展的视频ID匹配模式
        patterns = [
            r'video/(\d+)',
            r'aweme_id=(\d+)',
            r'/(\d{19})/',
            r'v\.douyin\.com/[a-zA-Z0-9]+.*?video/(\d+)',
        ]
        
        for pattern in patterns:
            match = re.search(pattern, url)
            if match:
                return match.group(1)
        
        if "v.douyin.com" in url:
            raise ValueError(f"抖音短链接可能已过期或无效: {url}")
        else:
            raise ValueError(f"无法识别的抖音链接格式: {url}")

    def generate_random_mstoken(self) -> str:
        """生成随机msToken"""
        return ''.join(random.choices(string.ascii_letters + string.digits + '_-', k=128))

    def generate_simple_signature(self, params: dict) -> str:
        """生成简单的签名参数（替代复杂的a_bogus）"""
        # 这里实现简化的签名逻辑
        # 在实际使用中，你可能需要更复杂的签名算法
        timestamp = str(get_timestamp())
        param_str = '&'.join([f"{k}={v}" for k, v in sorted(params.items())])
        return f"simple_{hash(param_str + timestamp) % 1000000}"

    def fetch_video_info_improved(self, video_url: str, max_retries: int = 3) -> dict:
        """改进的视频信息获取方法"""
        last_exception = None
        
        for attempt in range(max_retries):
            try:
                print(f"🔄 获取视频信息 (改进版，尝试 {attempt + 1}/{max_retries})")
                
                aweme_id = self.extract_video_id(video_url)
                if not aweme_id:
                    raise ValueError(f"无法从URL中提取视频ID: {video_url}")
                
                # 构建请求参数
                params = ImprovedRequestModel().model_dump()
                params["aweme_id"] = aweme_id
                params["msToken"] = self.generate_random_mstoken()
                
                # 移除None值
                params = {k: v for k, v in params.items() if v is not None}
                
                # 构建URL
                query_str = urlencode(params)
                full_url = f"{DOUYIN_DOMAIN}{DouyinImprovedConfig.ENDPOINTS['POST_DETAIL']}?{query_str}"
                
                print("Request URL:", full_url[:100] + "..." if len(full_url) > 100 else full_url)
                
                # 添加随机延迟，避免被限制
                if attempt > 0:
                    delay = random.uniform(1, 3)
                    print(f"⏳ 随机延迟 {delay:.1f} 秒...")
                    time.sleep(delay)
                
                # 发送请求
                response = self.session.get(full_url, timeout=30)
                response.raise_for_status()
                
                print("✅ Response Status:", response.status_code)
                
                # 检查响应内容
                if not response.text.strip():
                    error_msg = f"API返回空响应 (状态码: {response.status_code})"
                    print(f"⚠️ {error_msg}")
                    
                    if attempt < max_retries - 1:
                        wait_time = (attempt + 1) * 3
                        print(f"⏳ 等待 {wait_time} 秒后重试...")
                        time.sleep(wait_time)
                        continue
                    else:
                        raise ValueError(f"{error_msg}，建议使用yt-dlp备用方案")
                
                # 解析JSON
                try:
                    json_data = response.json()
                    print("✅ JSON解析成功")
                except json.JSONDecodeError as e:
                    print(f"❌ JSON解析失败: {e}")
                    print(f"响应内容前500字符: {response.text[:500]}")
                    
                    if attempt < max_retries - 1:
                        time.sleep(2)
                        continue
                    else:
                        raise ValueError(f"API响应不是有效的JSON格式: {e}")
                
                # 检查响应结构
                if not json_data.get('aweme_detail'):
                    print(f"⚠️ 缺少aweme_detail字段")
                    print(f"实际返回字段: {list(json_data.keys()) if isinstance(json_data, dict) else 'Not a dict'}")
                    
                    if attempt < max_retries - 1:
                        time.sleep(3)
                        continue
                    else:
                        # 尝试处理其他可能的响应格式
                        if isinstance(json_data, dict) and 'data' in json_data:
                            return {'aweme_detail': json_data['data']}
                        raise ValueError(f"API返回数据格式不正确: {json_data}")
                
                print("✅ 成功获取视频信息")
                return json_data
                
            except requests.exceptions.RequestException as e:
                last_exception = e
                print(f"⚠️ 网络请求失败 (尝试 {attempt + 1}/{max_retries}): {e}")
                if attempt < max_retries - 1:
                    time.sleep(2)
                    continue
                    
            except Exception as e:
                last_exception = e
                print(f"⚠️ 其他错误 (尝试 {attempt + 1}/{max_retries}): {e}")
                if attempt < max_retries - 1:
                    time.sleep(1)
                    continue
        
        # 所有重试失败
        error_msg = f"经过 {max_retries} 次尝试后仍然失败"
        if last_exception:
            error_msg += f": {last_exception}"
        print(f"❌ {error_msg}")
        raise ValueError(f"获取视频信息失败，{error_msg}。建议使用yt-dlp备用方案")

    def download(
            self,
            video_url: str,
            output_dir: Union[str, None] = None,
            quality: DownloadQuality = "fast",
            need_video: Optional[bool] = False
    ) -> AudioDownloadResult:
        """改进的下载方法"""
        try:
            print(f"正在使用改进版下载器下载视频: {video_url}")
            
            if output_dir is None:
                output_dir = get_data_dir()
            if not output_dir:
                output_dir = self.cache_data
            os.makedirs(output_dir, exist_ok=True)
            
            # 获取视频信息
            video_data = self.fetch_video_info_improved(video_url)
            aweme_detail = video_data.get('aweme_detail', {})
            
            if not aweme_detail:
                raise ValueError("视频详情获取失败，可能视频已被删除或链接无效")
            
            # 生成输出文件路径
            video_id = aweme_detail.get('aweme_id', 'unknown')
            output_path = os.path.join(output_dir, f"{video_id}.mp3")
            
            # 获取音频URL
            music = aweme_detail.get('music', {})
            play_url = music.get('play_url', {})
            
            # 尝试多种音频URL获取方式
            audio_url = None
            if isinstance(play_url, dict):
                audio_url = play_url.get('uri') or play_url.get('url')
                if not audio_url and 'url_list' in play_url:
                    url_list = play_url['url_list']
                    if url_list and len(url_list) > 0:
                        audio_url = url_list[0]
            elif isinstance(play_url, str):
                audio_url = play_url
            
            if not audio_url:
                raise ValueError("无法获取音频下载地址，可能该视频没有音频或已被限制")
            
            print(f"音频下载地址: {audio_url}")
            
            # 下载音频
            try:
                audio_response = self.session.get(audio_url, timeout=60)
                audio_response.raise_for_status()
                
                with open(output_path, 'wb') as f:
                    f.write(audio_response.content)
                    
                print(f"✅ 音频下载完成: {output_path}")
            except Exception as e:
                raise ValueError(f"音频下载失败: {e}")
            
            # 提取标签
            tags = []
            video_tags = aweme_detail.get('video_tag', []) or []
            for tag in video_tags:
                if isinstance(tag, dict) and tag.get('tag_name'):
                    tags.append(tag['tag_name'])
            
            # 获取封面URL
            cover_url = None
            video_info = aweme_detail.get('video', {})
            if video_info.get('cover_original_scale', {}).get('url_list'):
                cover_url = video_info['cover_original_scale']['url_list'][0]
            elif video_info.get('cover', {}).get('url_list'):
                cover_url = video_info['cover']['url_list'][0]
            
            return AudioDownloadResult(
                file_path=output_path,
                title=aweme_detail.get('desc', '') or aweme_detail.get('item_title', ''),
                duration=video_info.get('duration', 0),
                cover_url=cover_url,
                platform="douyin",
                video_id=video_id,
                raw_info={
                    'tags': (aweme_detail.get('caption', '') + ' '.join(tags)).strip(),
                },
                video_path=None
            )
            
        except Exception as e:
            print(f"❌ 改进版下载器失败: {e}")
            raise e


if __name__ == '__main__':
    downloader = DouyinImprovedDownloader()
    
    test_url = '7.43 11/16 gba:/ j@P.xS 以"马成钢"的视角打开《抓娃娃》笼中鸟，何时飞 # 独白 # 人物故事  https://v.douyin.com/0pcFVdG_lx4/ 复制此链接，打开Dou音搜索，直接观看视频！'
    
    try:
        result = downloader.download(test_url)
        print("下载成功:", result.file_path)
    except Exception as e:
        print("下载失败:", e)