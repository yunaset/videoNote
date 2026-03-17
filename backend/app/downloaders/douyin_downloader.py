import datetime
import json
import os
import re
from typing import Union, Optional
from urllib.parse import quote, urlencode

import httpx
import requests
from pydantic import BaseModel

from app.downloaders.base import Downloader
from app.downloaders.douyin_helper.abogus import ABogus
from app.enmus.note_enums import DownloadQuality
from app.models.audio_model import AudioDownloadResult
from app.services.cookie_manager import CookieConfigManager
from app.utils.path_helper import get_data_dir
from dotenv import load_dotenv

load_dotenv()
DOUYIN_DOMAIN = "https://www.douyin.com"

cfm=CookieConfigManager()
def get_timestamp(unit: str = "milli"):
    """
    根据给定的单位获取当前时间 (Get the current time based on the given unit)

    Args:
        unit (str): 时间单位，可以是 "milli"、"sec"、"min" 等
            (The time unit, which can be "milli", "sec", "min", etc.)

    Returns:
        int: 根据给定单位的当前时间 (The current time based on the given unit)
    """

    now = datetime.datetime.utcnow() - datetime.datetime(1970, 1, 1)
    if unit == "milli":
        return int(now.total_seconds() * 1000)
    elif unit == "sec":
        return int(now.total_seconds())
    elif unit == "min":
        return int(now.total_seconds() / 60)
    else:
        raise ValueError("Unsupported time unit")


class DouyinConfig:
    # 改进的请求头配置，基于成功的开源项目
    HEADERS = {
        "Accept": "application/json, text/plain, */*",
        "Accept-Encoding": "gzip, deflate, br, zstd",
        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8,en-GB;q=0.7,en-US;q=0.6",
        "Cache-Control": "no-cache",
        "Connection": "keep-alive",
        "Host": "www.douyin.com",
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

    PROXIES = {
        "http": None,
        "https": None,
    }

    MS_TOKEN = {
        "url": "https://mssdk.bytedance.com/web/report",
        "magic": 538969122,
        "version": 1,
        "dataType": 8,
        "strData": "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",
        "User-Agent": "5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/117.0.0.0 Safari/537.36 Edg/117.0.2045.47"
    }

    TTWID = {
        "url": "https://ttwid.bytedance.com/ttwid/union/register/",
        "data": '{"region":"cn","aid":1768,"needFid":false,"service":"www.ixigua.com","migrate_info":{"ticket":"","source":"node"},"cbUrlProtocol":"https","union":true}'
    }


class BaseRequestModel(BaseModel):
    # 改进的请求参数配置，模拟更真实的浏览器环境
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
    browser_platform: str = "MacIntel"  # 改为MacIntel以匹配User-Agent
    browser_name: str = "Chrome"
    browser_version: str = "119.0.0.0"  # 匹配User-Agent版本
    browser_online: str = "true"
    engine_name: str = "Blink"
    engine_version: str = "119.0.0.0"
    os_name: str = "Mac OS"  # 匹配User-Agent
    os_version: str = "10.15.7"  # 匹配User-Agent
    cpu_core_num: int = 8
    device_memory: int = 8
    platform: str = "PC"
    downlink: str = "10"
    effective_type: str = "4g"
    from_user_page: str = "1"
    locate_query: str = "false"
    need_time_list: str = "1"
    pc_libra_divert: str = "Mac"
    publish_video_strategy_type: str = "2"
    round_trip_time: str = "0"
    show_live_replay_strategy: str = "1"
    time_list_query: str = "0"
    whale_cut_token: str = ""
    update_version_code: str = "170400"
    msToken: str = None


class DouyinDownloader(Downloader):
    def __init__(self, cookie=None):
        super().__init__()
        self.headers_config = DouyinConfig.HEADERS.copy()
        self.headers_config["Cookie"] = cfm.get('douyin')
        print(self.headers_config)
        self.proxies_config = DouyinConfig.PROXIES.copy()
        self.ttwid_config = DouyinConfig.TTWID.copy()
        self.ms_token_config = DouyinConfig.MS_TOKEN.copy()

    @staticmethod
    def find_url(string: str) -> list:
        url = re.findall('http[s]?://(?:[a-zA-Z]|[0-9]|[$-_@.&+]|[!*\(\),]|(?:%[0-9a-fA-F][0-9a-fA-F]))+', string)
        return url

    def extract_video_id(self, url: str) -> str:
        # 预处理：如果是分享文本，先提取URL
        if "http" in url and ("抖音" in url or "App" in url):
            from app.validators.video_url_validator import extract_url_from_text
            extracted_url = extract_url_from_text(url)
            if extracted_url != url:
                url = extracted_url
                
        video_url = self.find_url(url)

        if len(video_url):
            video_url = video_url[0]
            try:
                response = requests.head(video_url, allow_redirects=True, timeout=10)
                resolved_url = response.url
                print(f"短链接解析: {video_url} -> {resolved_url}")
                
                # 检查解析后的URL是否包含视频信息
                if "/video/" in resolved_url or "aweme_id=" in resolved_url:
                    url = resolved_url
                else:
                    print(f"解析后的URL无视频信息: {resolved_url}")
                    # 如果解析后的URL没有视频信息，尝试其他方法
                    pass
            except Exception as e:
                print(f"无法解析短链接 {video_url}: {e}")
                # 如果短链接解析失败，使用原URL继续尝试
                pass
        
        # 扩展的抖音视频ID匹配模式
        patterns = [
            r'video/(\d+)',
            r'aweme_id=(\d+)',
            r'/(\d{19})/',  # 抖音视频ID通常是19位数字
            r'v\.douyin\.com/[a-zA-Z0-9]+.*?video/(\d+)',
        ]
        
        for pattern in patterns:
            match = re.search(pattern, url)
            if match:
                return match.group(1)
        
        # 如果无法提取视频ID，尝试提供更有用的错误信息
        if "v.douyin.com" in url:
            print(f"抖音短链接可能已过期或无效: {url}")
            raise ValueError(f"抖音短链接可能已过期或无效，请使用新的有效链接: {url}")
        else:
            print(f"无法从URL中提取视频ID: {url}")
            raise ValueError(f"无法识别的抖音链接格式: {url}")

    def gen_real_msToken(self) -> str:
        try:
            payload = json.dumps(
                {
                    "magic": self.ms_token_config["magic"],
                    "version": self.ms_token_config["version"],
                    "dataType": self.ms_token_config["dataType"],
                    "strData": self.ms_token_config["strData"],
                    "tspFromClient": get_timestamp(),
                }
            )
            headers = {
                "User-Agent": self.headers_config["User-Agent"],
                "Content-Type": "application/json",
            }
            transport = httpx.HTTPTransport(retries=5)
            with httpx.Client(transport=transport) as client:
                try:
                    response = client.post(
                        self.ms_token_config["url"], content=payload, headers=headers
                    )
                    response.raise_for_status()

                    msToken = str(httpx.Cookies(response.cookies).get("msToken"))
                    if len(msToken) not in [120, 128]:
                        raise ValueError("响应内容：{0}， Douyin msToken API 的响应内容不符合要求。".format(msToken))

                    return msToken
                except Exception as e:
                    raise ValueError("Douyin msToken API 请求失败：{0}".format(e))
        except Exception as e:
            raise ValueError("Douyin msToken API{0}".format(e))

    def test_douyin_api_connectivity(self) -> bool:
        """测试抖音API的连通性"""
        try:
            test_url = "https://www.douyin.com"
            response = requests.get(test_url, headers=self.headers_config, timeout=10)
            print(f"抖音主站连通性测试: {response.status_code}")
            return response.status_code == 200
        except Exception as e:
            print(f"抖音主站连通性测试失败: {e}")
            return False

    def fetch_video_info(self, video_url: str, max_retries: int = 3) -> json:
        """
        获取视频信息，包含重试机制
        Args:
            video_url: 视频URL
            max_retries: 最大重试次数
        Returns:
            视频信息的JSON数据
        """
        last_exception = None
        
        for attempt in range(max_retries):
            try:
                print(f"🔄 获取视频信息 (尝试 {attempt + 1}/{max_retries})")
                
                # 首先测试基本连通性
                if attempt == 0 and not self.test_douyin_api_connectivity():
                    print("警告: 无法连接到抖音服务器，可能存在网络问题")
                
                aweme_id = self.extract_video_id(video_url)
                if not aweme_id:
                    raise ValueError(f"无法从URL中提取视频ID: {video_url}")
                    
                kwargs = self.headers_config.copy()
                print("@headers:", {k: v for k, v in kwargs.items() if k != 'Cookie'})  # 不打印Cookie
                
                base_params = BaseRequestModel().model_dump()
                
                # 尝试生成msToken，失败时使用空值
                try:
                    base_params["msToken"] = self.gen_real_msToken()
                    print("✅ msToken生成成功")
                except Exception as e:
                    print(f"⚠️ 生成msToken失败: {e}，使用随机值继续")
                    # 使用简单的随机msToken作为备选
                    import random
                    import string
                    base_params["msToken"] = ''.join(random.choices(string.ascii_letters + string.digits, k=128))

                base_params["aweme_id"] = aweme_id
                
                # 生成签名
                bogus = ABogus()
                ab_value = bogus.get_value(base_params)
                a_bogus = quote(ab_value, safe='')
                print("@a_bogus:", a_bogus[:50] + "..." if len(a_bogus) > 50 else a_bogus)
                
                query_str = urlencode(base_params)
                full_url = f"{DOUYIN_DOMAIN}/aweme/v1/web/aweme/detail/?{query_str}&a_bogus={a_bogus}"

                print("Request URL:", full_url[:100] + "..." if len(full_url) > 100 else full_url)

                # 添加session复用，提高连接效率
                session = requests.Session()
                session.headers.update(kwargs)
                
                # 发送请求，增加超时时间和重试机制
                response = session.get(full_url, timeout=30, allow_redirects=True)
                response.raise_for_status()

                print("✅ Response Status:", response.status_code)
                print("Response Headers:", dict(response.headers))
                
                # 检查响应内容长度
                content_length = len(response.text)
                print(f"Response Length: {content_length}")
                
                if content_length > 0:
                    print("Response Text Preview:", response.text[:200] + "..." if len(response.text) > 200 else response.text)
            
                # 检查响应内容
                if not response.text.strip():
                    error_msg = f"API返回空响应 (状态码: {response.status_code})"
                    if response.status_code == 429:
                        error_msg += " - 请求频率过高"
                    elif response.status_code == 403:
                        error_msg += " - 访问被拒绝，可能需要有效Cookie"
                    elif response.status_code == 404:
                        error_msg += " - 视频不存在或已被删除"
                    else:
                        error_msg += " - 可能是反爬限制"
                    
                    print(f"⚠️ {error_msg}")
                    
                    # 如果不是最后一次尝试，等待后重试
                    if attempt < max_retries - 1:
                        import time
                        wait_time = (attempt + 1) * 3  # 增加等待时间
                        print(f"⏳ 等待 {wait_time} 秒后重试...")
                        time.sleep(wait_time)
                        continue
                    else:
                        raise ValueError(f"{error_msg}，建议使用yt-dlp备用方案")

                # 尝试解析JSON
                try:
                    json_data = response.json()
                    print("✅ JSON解析成功")
                except json.JSONDecodeError as e:
                    print(f"❌ JSON解析失败: {e}")
                    print(f"原始响应前500字符: {response.text[:500]}")
                    if attempt < max_retries - 1:
                        print("⏳ 2秒后重试...")
                        import time
                        time.sleep(2)
                        continue
                    else:
                        raise ValueError(f"API响应不是有效的JSON格式: {e}")
                
                # 检查API响应结构
                if not json_data.get('aweme_detail'):
                    error_msg = f"API返回的数据格式不正确，缺少aweme_detail字段"
                    print(f"⚠️ {error_msg}")
                    print(f"实际返回数据键: {list(json_data.keys()) if isinstance(json_data, dict) else 'Not a dict'}")
                    if attempt < max_retries - 1:
                        print("⏳ 3秒后重试...")
                        import time
                        time.sleep(3)
                        continue
                    else:
                        raise ValueError(f"{error_msg}: {json_data}")
                    
                # 成功获取数据
                print("✅ 成功获取视频信息")
                return json_data
                
            except requests.exceptions.Timeout as e:
                last_exception = e
                print(f"⚠️ 请求超时 (尝试 {attempt + 1}/{max_retries}): {e}")
                if attempt < max_retries - 1:
                    import time
                    time.sleep(2)
                    continue
                    
            except requests.exceptions.RequestException as e:
                last_exception = e
                print(f"⚠️ 网络请求失败 (尝试 {attempt + 1}/{max_retries}): {e}")
                if attempt < max_retries - 1:
                    import time
                    time.sleep(1)
                    continue
                    
            except Exception as e:
                last_exception = e
                print(f"⚠️ 其他错误 (尝试 {attempt + 1}/{max_retries}): {e}")
                if attempt < max_retries - 1:
                    import time
                    time.sleep(1)
                    continue
        
        # 所有重试都失败了
        error_msg = f"经过 {max_retries} 次尝试后仍然失败"
        if last_exception:
            error_msg += f": {last_exception}"
        print(f"❌ {error_msg}")
        raise ValueError(f"获取视频信息失败，{error_msg}。建议使用智能下载器的yt-dlp备用方案")

    def download(
            self,
            video_url: str,
            output_dir: Union[str, None] = None,
            quality: DownloadQuality = "fast",
            need_video: Optional[bool] = False
    ) -> AudioDownloadResult:
        try:
            print(
                f"正在下载视频: {video_url}，保存路径: {output_dir}，质量: {quality}"
            )
            if output_dir is None:
                output_dir = get_data_dir()
            if not output_dir:
                output_dir = self.cache_data
            os.makedirs(output_dir, exist_ok=True)

            output_path = os.path.join(output_dir, "%(id)s.%(ext)s")

            video_data = self.fetch_video_info(video_url)
            aweme_detail = video_data.get('aweme_detail', {})
            
            if not aweme_detail:
                raise ValueError("视频详情获取失败，可能视频已被删除或链接无效")
            
            output_path = output_path % {
                "id": aweme_detail.get('aweme_id', 'unknown'),
                "ext": "mp3",
            }
            
            # 获取音频URL
            music = aweme_detail.get('music', {})
            play_url = music.get('play_url', {})
            audio_url = play_url.get('uri') or play_url.get('url_list', [None])[0]
            
            if not audio_url:
                raise ValueError("无法获取音频下载地址，可能该视频没有音频或已被限制")
            
            # 下载音频
            try:
                audio_response = requests.get(audio_url, headers=self.headers_config, timeout=30)
                audio_response.raise_for_status()
                
                with open(output_path, 'wb') as f:
                    f.write(audio_response.content)
                    
                print(f"音频下载完成: {audio_url}")
            except Exception as e:
                raise ValueError(f"音频下载失败: {e}")
            
            # 提取标签
            tags = []
            video_tags = aweme_detail.get('video_tag', []) or []
            for tag in video_tags:
                if isinstance(tag, dict) and tag.get('tag_name'):
                    tags.append(tag['tag_name'])

            # 安全获取封面URL
            cover_url = None
            video_info = aweme_detail.get('video', {})
            if video_info.get('cover_original_scale', {}).get('url_list'):
                cover_url = video_info['cover_original_scale']['url_list'][0]
            elif video_info.get('cover', {}).get('url_list'):
                cover_url = video_info['cover']['url_list'][0]

            return AudioDownloadResult(
                file_path=output_path,
                title=aweme_detail.get('item_title') or aweme_detail.get('desc', ''),
                duration=video_info.get('duration', 0),
                cover_url=cover_url,
                platform="douyin",
                video_id=aweme_detail.get('aweme_id'),
                raw_info={
                    'tags': (aweme_detail.get('caption', '') + ''.join(tags)).strip(),
                },
                video_path=None  # ❗音频下载不包含视频路径
            )
        except Exception as e:
            raise e

    def download_video(self, video_url: str, output_dir: Union[str, None] = None) -> str:
        try:
            if output_dir is None:
                output_dir = get_data_dir()
            if not output_dir:
                output_dir = self.cache_data
            os.makedirs(output_dir, exist_ok=True)

            video_id = self.extract_video_id(video_url)
            if not video_id:
                raise ValueError(f"无法从URL中提取视频ID: {video_url}")
                
            video_path = os.path.join(output_dir, f"{video_id}.mp4")
            if os.path.exists(video_path):
                return video_path

            output_path = os.path.join(output_dir, "%(id)s.%(ext)s")

            video_data = self.fetch_video_info(video_url)
            aweme_detail = video_data.get('aweme_detail', {})
            
            if not aweme_detail:
                raise ValueError("视频详情获取失败，可能视频已被删除或链接无效")
                
            output_path = output_path % {
                "id": aweme_detail.get('aweme_id', video_id),
                "ext": "mp4",
            }

            # 获取视频下载地址
            video_info = aweme_detail.get('video', {})
            download_addr = video_info.get('download_addr', {})
            url_list = download_addr.get('url_list', [])
            
            if not url_list:
                # 备用地址
                play_addr = video_info.get('play_addr', {})
                url_list = play_addr.get('url_list', [])
            
            if not url_list:
                raise ValueError("无法获取视频下载地址，可能该视频已被限制")
                
            video_url_download = url_list[0]
            
            try:
                video_response = requests.get(
                    video_url_download, 
                    allow_redirects=True, 
                    headers=self.headers_config,
                    timeout=60
                )
                video_response.raise_for_status()

                with open(output_path, 'wb') as f:
                    f.write(video_response.content)
                    
                print(f"视频下载完成: {video_url_download}")
                return output_path
                
            except Exception as e:
                raise ValueError(f"视频下载失败: {e}")
                
        except Exception as e:
            print(f"视频下载过程失败: {e}")
            raise ValueError(f"视频下载过程失败: {e}")



if __name__ == '__main__':
    dy = DouyinDownloader(
        cookie='')

    dy.download(
        '7.43 11/16 gba:/ j@P.xS 以“马成钢”的视角打开《抓娃娃》笼中鸟，何时飞 # 独白 # 人物故事  https://v.douyin.com/0pcFVdG_lx4/ 复制此链接，打开Dou音搜索，直接观看视频！'
    )
