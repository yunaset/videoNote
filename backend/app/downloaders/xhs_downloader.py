import os
import re
import asyncio
import subprocess
import json
from abc import ABC
from typing import Union, Optional, Dict
from pathlib import Path

import httpx
from app.downloaders.base import Downloader, DownloadQuality, QUALITY_MAP
from app.models.notes_model import AudioDownloadResult
from app.utils.path_helper import get_data_dir
from app.utils.url_parser import extract_video_id


class XHSDownloader(Downloader, ABC):
    def __init__(self):
        super().__init__()
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
            "Accept": "application/json, text/plain, */*",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            "Accept-Encoding": "gzip, deflate, br",
            "Connection": "keep-alive",
            "Referer": "https://www.xiaohongshu.com/",
            "Origin": "https://www.xiaohongshu.com",
            "Sec-Fetch-Dest": "empty",
            "Sec-Fetch-Mode": "cors",
            "Sec-Fetch-Site": "same-origin",
            "X-Requested-With": "XMLHttpRequest",
        }
        
    def extract_video_id(self, url: str) -> Optional[str]:
        """从小红书URL中提取视频ID"""
        
        # 预处理：如果是分享文本，先提取URL
        if "http" in url and ("小红书" in url or "App" in url):
            from app.validators.video_url_validator import extract_url_from_text
            extracted_url = extract_url_from_text(url)
            if extracted_url != url:
                url = extracted_url
        
        # 从URL中提取视频ID
        url_patterns = [
            r'https://www\.xiaohongshu\.com/explore/([a-zA-Z0-9]+)',
            r'https://www\.xiaohongshu\.com/discovery/item/([a-zA-Z0-9]+)',
            r'https://www\.xiaohongshu\.com/user/profile/[^/]+/([a-zA-Z0-9]+)',
            r'https?://xhslink\.com/[a-zA-Z]/([a-zA-Z0-9]+)',  # 匹配 http://xhslink.com/n/xxx 格式
            r'https?://xhslink\.com/([a-zA-Z0-9]+)',  # 匹配 http://xhslink.com/xxx 格式
        ]
        
        for pattern in url_patterns:
            match = re.search(pattern, url)
            if match:
                return match.group(1)
        return None

    async def get_video_info(self, video_id: str) -> Optional[Dict]:
        """获取小红书视频信息 - 使用多种方法尝试"""
        
        # 方法1: 尝试主要API端点
        methods = [
            self._try_main_api,
            self._try_explore_page,
            self._try_mobile_api,
        ]
        
        for i, method in enumerate(methods):
            try:
                if i > 0:
                    # 方法间等待
                    await asyncio.sleep(1)
                    
                result = await method(video_id)
                if result:
                    return result
            except Exception as e:
                print(f"方法 {method.__name__} 失败: {e}")
                continue
        
        return None
    
    async def _try_main_api(self, video_id: str, retry_count: int = 3) -> Optional[Dict]:
        """尝试主要API端点"""
        for attempt in range(retry_count):
            try:
                if attempt > 0:
                    # 重试前等待
                    await asyncio.sleep(2 * attempt)
                    print(f"主API重试第 {attempt + 1} 次")
                
                api_url = "https://www.xiaohongshu.com/api/sns/web/v1/feed"
                
                params = {
                    "source_note_id": video_id,
                    "image_formats": "jpg,webp,avif",
                    "extra": '{"need_body_topic":"1"}',
                    "xhsshare": "CopyLink",
                    "appuid": "xhswebapp",
                    "apptime": "1700000000",
                    "clientBuild": "1.0.0",
                }
                
                async with httpx.AsyncClient(headers=self.headers, timeout=30, follow_redirects=True) as client:
                    response = await client.get(api_url, params=params)
                    
                    if response.status_code == 429:  # 请求过于频繁
                        print(f"请求过于频繁，等待重试...")
                        await asyncio.sleep(5)
                        continue
                    
                    if response.status_code != 200:
                        print(f"主API请求失败: {response.status_code}")
                        print(f"响应内容: {response.text[:500]}")
                        if attempt < retry_count - 1:
                            continue
                        return None
                    
                    data = response.json()
                    print(f"主API响应数据结构: {list(data.keys()) if isinstance(data, dict) else type(data)}")
                    
                    if not data.get("success"):
                        print(f"主API返回错误: {data.get('msg', '未知错误')}")
                        if attempt < retry_count - 1:
                            continue
                        return None
                    
                    return self._parse_video_data(data, video_id)
                    
            except Exception as e:
                print(f"主API方法失败 (尝试 {attempt + 1}): {e}")
                if attempt == retry_count - 1:
                    return None
                continue
        
        return None
    
    async def _try_explore_page(self, video_id: str) -> Optional[Dict]:
        """尝试通过探索页面获取视频信息"""
        try:
            page_url = f"https://www.xiaohongshu.com/explore/{video_id}"
            
            async with httpx.AsyncClient(headers=self.headers, timeout=30, follow_redirects=True) as client:
                response = await client.get(page_url)
                
                if response.status_code != 200:
                    print(f"探索页面请求失败: {response.status_code}")
                    return None
                
                html_content = response.text
                
                # 尝试从页面中提取JSON数据
                import json
                patterns = [
                    r'window\.__INITIAL_STATE__\s*=\s*({.*?});',
                    r'window\.__INITIAL_SSR_STATE__\s*=\s*({.*?});',
                    r'__INITIAL_STATE__\s*=\s*({.*?});',
                ]
                
                for pattern in patterns:
                    match = re.search(pattern, html_content, re.DOTALL)
                    if match:
                        try:
                            data = json.loads(match.group(1))
                            video_info = self._parse_page_data(data, video_id)
                            if video_info:
                                return video_info
                        except json.JSONDecodeError:
                            continue
                
                print("无法从探索页面提取视频数据")
                return None
                
        except Exception as e:
            print(f"探索页面方法失败: {e}")
            return None
    
    async def _try_mobile_api(self, video_id: str) -> Optional[Dict]:
        """尝试移动端API"""
        try:
            mobile_headers = {
                **self.headers,
                "User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 16_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.0 Mobile/15E148 Safari/604.1",
            }
            
            api_url = "https://www.xiaohongshu.com/api/sns/web/v2/note/feed"
            
            params = {
                "note_id": video_id,
                "cursor": "",
                "top": 1,
                "image_scenes": "FD_PRV_WEBP,FD_WM_WEBP",
            }
            
            async with httpx.AsyncClient(headers=mobile_headers, timeout=30) as client:
                response = await client.get(api_url, params=params)
                
                if response.status_code != 200:
                    print(f"移动API请求失败: {response.status_code}")
                    return None
                
                data = response.json()
                return self._parse_video_data(data, video_id)
                
        except Exception as e:
            print(f"移动API方法失败: {e}")
            return None
    
    def _parse_video_data(self, data: Dict, video_id: str) -> Optional[Dict]:
        """解析API返回的视频数据"""
        try:
            items = data.get("data", {}).get("items", [])
            if not items:
                print("未找到视频数据")
                return None
            
            note_card = items[0].get("note_card")
            if not note_card:
                print("视频数据格式异常")
                return None
            
            # 检查是否为视频类型
            if note_card.get("type") != "video":
                print("该内容不是视频类型")
                return None
            
            # 提取视频信息
            video_info = {
                "id": video_id,
                "title": note_card.get("display_title", "").strip() or note_card.get("title", "").strip(),
                "desc": note_card.get("desc", "").strip(),
                "author": note_card.get("user", {}).get("nickname", ""),
                "author_id": note_card.get("user", {}).get("user_id", ""),
                "publish_time": note_card.get("time", ""),
                "video_url": None,
                "cover_url": None,
                "duration": 0,
            }
            
            # 提取视频下载地址
            video = note_card.get("video")
            if video and video.get("media"):
                # 获取最高质量的视频
                media_list = video["media"]["stream"]["h264"]
                if media_list:
                    # 选择最高清晰度
                    best_quality = max(media_list, key=lambda x: x.get("quality", 0))
                    video_info["video_url"] = best_quality.get("master_url")
            
            # 提取封面图
            images = note_card.get("image_list", [])
            if images:
                video_info["cover_url"] = images[0].get("url_default", "")
            
            return video_info
            
        except Exception as e:
            print(f"解析视频数据失败: {e}")
            return None
    
    def _parse_page_data(self, data: Dict, video_id: str) -> Optional[Dict]:
        """解析页面数据"""
        try:
            # 尝试不同的数据结构路径
            note_data = None
            possible_paths = [
                ["note", "noteDetailMap", video_id],
                ["noteDetail", video_id],
                ["note", video_id],
            ]
            
            for path in possible_paths:
                temp_data = data
                for key in path:
                    temp_data = temp_data.get(key, {})
                    if not temp_data:
                        break
                if temp_data:
                    note_data = temp_data
                    break
            
            if not note_data:
                return None
            
            # 检查是否为视频
            if note_data.get("type") != "video":
                return None
            
            video_info = {
                "id": video_id,
                "title": note_data.get("title", "").strip(),
                "desc": note_data.get("desc", "").strip(),
                "author": note_data.get("user", {}).get("nickname", ""),
                "author_id": note_data.get("user", {}).get("userId", ""),
                "publish_time": note_data.get("time", ""),
                "video_url": None,
                "cover_url": None,
                "duration": 0,
            }
            
            # 提取视频URL
            video_data = note_data.get("video", {})
            if video_data:
                # 尝试不同的视频URL字段
                video_url = (video_data.get("originVideoKey") or 
                           video_data.get("videoKey") or
                           video_data.get("stream", {}).get("h264", [{}])[0].get("masterUrl"))
                
                if video_url and not video_url.startswith("http"):
                    video_url = f"https://sns-video-bd.xhscdn.com/{video_url}"
                
                video_info["video_url"] = video_url
            
            return video_info
            
        except Exception as e:
            print(f"解析页面数据失败: {e}")
            return None

    async def download_video_file(self, video_url: str, output_path: str) -> bool:
        """下载视频文件"""
        try:
            async with httpx.AsyncClient(headers=self.headers, timeout=60) as client:
                async with client.stream("GET", video_url) as response:
                    if response.status_code != 200:
                        print(f"下载请求失败: {response.status_code}")
                        return False
                    
                    # 确保目录存在
                    os.makedirs(os.path.dirname(output_path), exist_ok=True)
                    
                    with open(output_path, "wb") as f:
                        async for chunk in response.aiter_bytes(8192):
                            f.write(chunk)
                    
                    return True
        except Exception as e:
            print(f"下载视频失败: {e}")
            return False

    def download(
        self,
        video_url: str,
        output_dir: Union[str, None] = None,
        quality: DownloadQuality = "fast",
        need_video: Optional[bool] = False
    ) -> AudioDownloadResult:
        if output_dir is None:
            output_dir = get_data_dir()
        if not output_dir:
            output_dir = self.cache_data
        os.makedirs(output_dir, exist_ok=True)

        # 提取视频ID
        video_id = self.extract_video_id(video_url)
        if not video_id:
            raise ValueError(f"无效的小红书链接: {video_url}")

        # 尝试yt-dlp下载方法
        try:
            return self._download_with_ytdlp(video_url, video_id, output_dir, quality, need_video)
        except Exception as e:
            print(f"yt-dlp下载失败: {e}")
            # 回退到API方法
            return self._download_with_api(video_id, output_dir, quality, need_video)
    
    def _download_with_ytdlp(
        self,
        video_url: str,
        video_id: str,
        output_dir: str,
        quality: DownloadQuality,
        need_video: bool
    ) -> AudioDownloadResult:
        """使用yt-dlp下载小红书视频"""
        
        # 检查yt-dlp是否可用
        try:
            subprocess.run(["yt-dlp", "--version"], capture_output=True, check=True)
        except (subprocess.CalledProcessError, FileNotFoundError):
            raise Exception("yt-dlp未安装或不可用")
        
        video_path = os.path.join(output_dir, f"{video_id}.%(ext)s")
        audio_path = os.path.join(output_dir, f"{video_id}.mp3")
        
        # 使用yt-dlp获取视频信息
        info_cmd = [
            "yt-dlp",
            "--dump-json",
            "--no-download",
            video_url
        ]
        
        info_result = subprocess.run(info_cmd, capture_output=True, text=True)
        if info_result.returncode != 0:
            raise Exception(f"获取视频信息失败: {info_result.stderr}")
        
        try:
            video_info = json.loads(info_result.stdout)
        except json.JSONDecodeError:
            raise Exception("解析视频信息失败")
        
        # 下载音频
        audio_cmd = [
            "yt-dlp",
            "-f", "bestaudio/best",
            "--extract-audio",
            "--audio-format", "mp3",
            "--audio-quality", f"{QUALITY_MAP.get(quality, '64')}K",
            "-o", audio_path.replace(".mp3", ".%(ext)s"),
            video_url
        ]
        
        audio_result = subprocess.run(audio_cmd, capture_output=True, text=True)
        if audio_result.returncode != 0:
            raise Exception(f"音频下载失败: {audio_result.stderr}")
        
        # 确保音频文件存在
        if not os.path.exists(audio_path):
            # 尝试查找实际下载的文件
            for ext in ['mp3', 'm4a', 'webm', 'mp4']:
                alt_path = audio_path.replace('.mp3', f'.{ext}')
                if os.path.exists(alt_path):
                    if ext != 'mp3':
                        # 转换为mp3
                        ffmpeg_cmd = [
                            "ffmpeg", "-i", alt_path,
                            "-vn", "-acodec", "mp3",
                            "-ab", f"{QUALITY_MAP.get(quality, '64')}k",
                            "-y", audio_path
                        ]
                        subprocess.run(ffmpeg_cmd, capture_output=True)
                        os.remove(alt_path)
                    break
            else:
                raise Exception("音频文件未找到")
        
        video_file_path = None
        if need_video:
            # 下载视频文件
            video_cmd = [
                "yt-dlp",
                "-f", "best[ext=mp4]/best",
                "-o", video_path,
                video_url
            ]
            
            video_result = subprocess.run(video_cmd, capture_output=True, text=True)
            if video_result.returncode == 0:
                # 查找实际的视频文件
                for ext in ['mp4', 'webm', 'mkv']:
                    check_path = os.path.join(output_dir, f"{video_id}.{ext}")
                    if os.path.exists(check_path):
                        video_file_path = check_path
                        break
        
        return AudioDownloadResult(
            file_path=audio_path,
            title=video_info.get("title", "无标题"),
            duration=int(video_info.get("duration", 0)),
            cover_url=video_info.get("thumbnail"),
            platform="xiaohongshu",
            video_id=video_id,
            raw_info=video_info,
            video_path=video_file_path
        )
    
    def _download_with_api(
        self,
        video_id: str,
        output_dir: str,
        quality: DownloadQuality,
        need_video: bool
    ) -> AudioDownloadResult:
        """使用API方法下载（回退方案）"""
        
        # 异步获取视频信息
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        
        try:
            video_info = loop.run_until_complete(self.get_video_info(video_id))
            if not video_info or not video_info.get("video_url"):
                raise ValueError("无法获取视频下载地址")

            # 下载视频文件
            video_path = os.path.join(output_dir, f"{video_id}.mp4")
            success = loop.run_until_complete(
                self.download_video_file(video_info["video_url"], video_path)
            )
            
            if not success:
                raise Exception("视频下载失败")

            # 使用ffmpeg提取音频
            audio_path = os.path.join(output_dir, f"{video_id}.mp3")
            
            ffmpeg_cmd = [
                "ffmpeg", "-i", video_path,
                "-vn", "-acodec", "mp3",
                "-ab", f"{QUALITY_MAP.get(quality, '64')}k",
                "-y", audio_path
            ]
            
            result = subprocess.run(ffmpeg_cmd, capture_output=True, text=True)
            if result.returncode != 0:
                raise Exception(f"音频转换失败: {result.stderr}")

            # 删除临时视频文件（如果不需要保留视频）
            if not need_video and os.path.exists(video_path):
                os.remove(video_path)
                video_path = None

            return AudioDownloadResult(
                file_path=audio_path,
                title=video_info["title"] or "无标题",
                duration=video_info["duration"],
                cover_url=video_info["cover_url"],
                platform="xiaohongshu",
                video_id=video_id,
                raw_info=video_info,
                video_path=video_path if need_video else None
            )
            
        finally:
            loop.close()

    def download_video(
        self,
        video_url: str,
        output_dir: Union[str, None] = None,
    ) -> str:
        """
        下载小红书视频，返回视频文件路径
        """
        if output_dir is None:
            output_dir = get_data_dir()
        os.makedirs(output_dir, exist_ok=True)

        # 提取视频ID
        video_id = self.extract_video_id(video_url)
        if not video_id:
            raise ValueError(f"无效的小红书链接: {video_url}")

        video_path = os.path.join(output_dir, f"{video_id}.mp4")
        if os.path.exists(video_path):
            return video_path

        # 优先尝试yt-dlp下载视频
        try:
            return self._download_video_with_ytdlp(video_url, video_id, output_dir)
        except Exception as e:
            print(f"yt-dlp视频下载失败: {e}")
            # 回退到API方法
            return self._download_video_with_api(video_id, output_dir)
    
    def _download_video_with_ytdlp(
        self,
        video_url: str,
        video_id: str,
        output_dir: str
    ) -> str:
        """使用yt-dlp下载小红书视频"""
        
        # 检查yt-dlp是否可用
        try:
            subprocess.run(["yt-dlp", "--version"], capture_output=True, check=True)
        except (subprocess.CalledProcessError, FileNotFoundError):
            raise Exception("yt-dlp未安装或不可用")
        
        # 确保输出目录存在
        os.makedirs(output_dir, exist_ok=True)
        
        video_path = os.path.join(output_dir, f"{video_id}.mp4")
        
        # 使用yt-dlp下载视频，添加更多参数确保稳定性
        video_cmd = [
            "yt-dlp",
            "-f", "best[ext=mp4]/best",
            "-o", os.path.join(output_dir, f"{video_id}.%(ext)s"),
            "--no-warnings",
            "--no-playlist",
            video_url
        ]
        
        result = subprocess.run(video_cmd, capture_output=True, text=True)
        if result.returncode != 0:
            print(f"yt-dlp stderr: {result.stderr}")
            print(f"yt-dlp stdout: {result.stdout}")
            raise Exception(f"yt-dlp视频下载失败: {result.stderr}")
        
        # 查找实际下载的视频文件
        for ext in ['mp4', 'webm', 'mkv', 'flv']:
            check_path = os.path.join(output_dir, f"{video_id}.{ext}")
            if os.path.exists(check_path):
                # 如果不是mp4，转换为mp4
                if ext != 'mp4':
                    try:
                        # 确保目标文件路径的目录存在
                        os.makedirs(os.path.dirname(video_path), exist_ok=True)
                        
                        ffmpeg_cmd = [
                            "ffmpeg", "-i", check_path,
                            "-c", "copy",  # 尽量不重新编码
                            "-y", video_path
                        ]
                        subprocess.run(ffmpeg_cmd, capture_output=True, check=True)
                        os.remove(check_path)  # 删除原文件
                    except subprocess.CalledProcessError:
                        # 如果copy失败，尝试重新编码
                        try:
                            ffmpeg_cmd = [
                                "ffmpeg", "-i", check_path,
                                "-c:v", "libx264", "-c:a", "aac",
                                "-y", video_path
                            ]
                            subprocess.run(ffmpeg_cmd, capture_output=True, check=True)
                            os.remove(check_path)
                        except subprocess.CalledProcessError as e:
                            print(f"FFmpeg转换失败: {e}")
                            # 如果转换失败，直接返回原文件
                            return check_path
                    return video_path
                else:
                    return check_path
        
        raise FileNotFoundError(f"视频文件未找到: {video_path}")
    
    def _download_video_with_api(
        self,
        video_id: str,
        output_dir: str
    ) -> str:
        """使用API方法下载视频（回退方案）"""
        
        # 确保输出目录存在
        os.makedirs(output_dir, exist_ok=True)
        
        video_path = os.path.join(output_dir, f"{video_id}.mp4")
        
        # 异步获取并下载视频
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        
        try:
            video_info = loop.run_until_complete(self.get_video_info(video_id))
            if not video_info:
                raise ValueError(f"无法获取视频ID {video_id} 的信息")
            
            video_url = video_info.get("video_url")
            if not video_url:
                print(f"视频信息: {video_info}")
                raise ValueError("无法获取视频下载地址")

            print(f"正在使用API下载视频: {video_url}")
            success = loop.run_until_complete(
                self.download_video_file(video_url, video_path)
            )
            
            if not success:
                raise Exception("视频下载失败")
                
            if not os.path.exists(video_path):
                raise FileNotFoundError(f"下载完成但文件不存在: {video_path}")

            return video_path
            
        finally:
            loop.close()

    def delete_video(self, video_path: str) -> str:
        """
        删除视频文件
        """
        if os.path.exists(video_path):
            os.remove(video_path)
            return f"视频文件已删除: {video_path}"
        else:
            return f"视频文件未找到: {video_path}"