import os
from abc import ABC
from typing import Union, Optional

import yt_dlp

from app.downloaders.base import Downloader, DownloadQuality
from app.models.audio_model import AudioDownloadResult
from app.utils.path_helper import get_data_dir
from app.utils.url_parser import extract_video_id


class DouyinYtDlpDownloader(Downloader, ABC):
    """基于yt-dlp的抖音下载器"""
    
    def __init__(self):
        super().__init__()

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

        output_path = os.path.join(output_dir, "%(id)s.%(ext)s")

        # yt-dlp配置，针对抖音平台优化
        ydl_opts = {
            'format': 'bestaudio[ext=m4a]/bestaudio/best',
            'outtmpl': output_path,
            'noplaylist': True,
            'quiet': False,
            # 抖音特殊配置
            'extractor_args': {
                'douyin': {
                    'use_mobile_ua': True,  # 使用移动端UA
                }
            },
            # 添加cookies支持（如果需要）
            'cookiefile': None,  # 可以指定cookie文件路径
        }

        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(video_url, download=True)
                video_id = info.get("id")
                title = info.get("title")
                duration = info.get("duration", 0)
                cover_url = info.get("thumbnail")
                ext = info.get("ext", "m4a")
                
                # 构建实际文件路径
                audio_path = os.path.join(output_dir, f"{video_id}.{ext}")
                
                # 提取标签信息
                tags = []
                if info.get('tags'):
                    tags = info.get('tags', [])
                
                # 从描述中提取额外信息作为tags
                description = info.get('description', '')
                if description:
                    tags.append(description)

                return AudioDownloadResult(
                    file_path=audio_path,
                    title=title,
                    duration=duration,
                    cover_url=cover_url,
                    platform="douyin",
                    video_id=video_id,
                    raw_info={'tags': ' '.join(tags).strip() if tags else ''},
                    video_path=None
                )
        except Exception as e:
            print(f"抖音视频下载失败: {e}")
            raise ValueError(f"抖音视频下载失败: {e}")

    def download_video(
        self,
        video_url: str,
        output_dir: Union[str, None] = None,
    ) -> str:
        """
        下载视频，返回视频文件路径
        """
        if output_dir is None:
            output_dir = get_data_dir()
        
        # 尝试提取video_id，如果失败使用临时ID
        try:
            video_id = extract_video_id(video_url, "douyin")
        except:
            # 如果提取失败，让yt-dlp处理ID提取
            video_id = "temp"
            
        video_path = os.path.join(output_dir, f"{video_id}.mp4")
        if video_id != "temp" and os.path.exists(video_path):
            return video_path
            
        os.makedirs(output_dir, exist_ok=True)
        output_path = os.path.join(output_dir, "%(id)s.%(ext)s")

        ydl_opts = {
            'format': 'bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]',
            'outtmpl': output_path,
            'noplaylist': True,
            'quiet': False,
            'merge_output_format': 'mp4',
            # 抖音特殊配置
            'extractor_args': {
                'douyin': {
                    'use_mobile_ua': True,
                }
            },
        }

        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(video_url, download=True)
                video_id = info.get("id")
                video_path = os.path.join(output_dir, f"{video_id}.mp4")

            if not os.path.exists(video_path):
                raise FileNotFoundError(f"视频文件未找到: {video_path}")

            return video_path
        except Exception as e:
            print(f"抖音视频下载失败: {e}")
            raise ValueError(f"抖音视频下载失败: {e}")