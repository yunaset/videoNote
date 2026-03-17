"""
抖音下载器备用方案
集成多种下载方式的智能备用系统
1. 尝试原生下载器
2. 尝试yt-dlp（如果有Cookie）
3. 提供用户友好的错误信息和解决建议
"""

import subprocess
import tempfile
import os
import json
from typing import Union, Optional
from pathlib import Path

from app.downloaders.base import Downloader
from app.enmus.note_enums import DownloadQuality
from app.models.audio_model import AudioDownloadResult
from app.utils.path_helper import get_data_dir

class DouyinAlternativeDownloader(Downloader):
    """抖音备用下载器"""
    
    def __init__(self):
        super().__init__()
        self.platform = "douyin"
    
    def check_yt_dlp_available(self) -> bool:
        """检查yt-dlp是否可用"""
        try:
            result = subprocess.run(['yt-dlp', '--version'], 
                                  capture_output=True, text=True, timeout=10)
            return result.returncode == 0
        except Exception:
            return False
    
    def download_with_yt_dlp(self, video_url: str, output_dir: str) -> dict:
        """使用yt-dlp下载"""
        try:
            # 构建yt-dlp命令
            cmd = [
                'yt-dlp',
                '--extract-flat',
                '--print', '%(id)s|%(title)s|%(duration)s|%(thumbnail)s',
                video_url
            ]
            
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
            
            if result.returncode == 0:
                # 解析输出
                output = result.stdout.strip()
                if '|' in output:
                    parts = output.split('|')
                    return {
                        'id': parts[0] if len(parts) > 0 else '',
                        'title': parts[1] if len(parts) > 1 else '',
                        'duration': parts[2] if len(parts) > 2 else '0',
                        'thumbnail': parts[3] if len(parts) > 3 else ''
                    }
            
            raise Exception(f"yt-dlp failed: {result.stderr}")
            
        except Exception as e:
            raise Exception(f"yt-dlp download failed: {e}")
    
    def download_audio_with_yt_dlp(self, video_url: str, output_dir: str) -> str:
        """使用yt-dlp下载音频"""
        try:
            output_template = os.path.join(output_dir, "%(id)s.%(ext)s")
            
            cmd = [
                'yt-dlp',
                '--extract-audio',
                '--audio-format', 'mp3',
                '--audio-quality', '0',
                '-o', output_template,
                video_url
            ]
            
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
            
            if result.returncode == 0:
                # 查找生成的文件
                for file in os.listdir(output_dir):
                    if file.endswith('.mp3'):
                        return os.path.join(output_dir, file)
            
            raise Exception(f"Audio download failed: {result.stderr}")
            
        except Exception as e:
            raise Exception(f"yt-dlp audio download failed: {e}")
    
    def download(
        self,
        video_url: str,
        output_dir: Union[str, None] = None,
        quality: DownloadQuality = "fast",
        need_video: Optional[bool] = False
    ) -> AudioDownloadResult:
        """下载音频（备用方案）"""
        
        print(f"🔄 使用备用方案下载抖音视频: {video_url}")
        
        if output_dir is None:
            output_dir = get_data_dir()
        if not output_dir:
            output_dir = self.cache_data
        
        os.makedirs(output_dir, exist_ok=True)
        
        # 检查yt-dlp是否可用
        if not self.check_yt_dlp_available():
            raise ValueError("备用下载器不可用: 请安装 yt-dlp (pip install yt-dlp)")
        
        try:
            # 获取视频信息
            video_info = self.download_with_yt_dlp(video_url, output_dir)
            
            # 下载音频
            audio_path = self.download_audio_with_yt_dlp(video_url, output_dir)
            
            return AudioDownloadResult(
                file_path=audio_path,
                title=video_info.get('title', '未知标题'),
                duration=int(video_info.get('duration', 0)),
                cover_url=video_info.get('thumbnail', ''),
                platform="douyin",
                video_id=video_info.get('id', ''),
                raw_info={
                    'source': 'yt-dlp',
                    'original_url': video_url
                },
                video_path=None
            )
            
        except Exception as e:
            print(f"❌ 备用下载器失败: {e}")
            raise ValueError(f"所有下载方案都失败了: {e}")

def install_yt_dlp():
    """安装yt-dlp"""
    try:
        subprocess.run(['pip', 'install', 'yt-dlp'], check=True)
        print("✅ yt-dlp 安装成功")
        return True
    except Exception as e:
        print(f"❌ yt-dlp 安装失败: {e}")
        return False

if __name__ == "__main__":
    # 测试备用下载器
    downloader = DouyinAlternativeDownloader()
    
    if not downloader.check_yt_dlp_available():
        print("yt-dlp 不可用，尝试安装...")
        install_yt_dlp()
    
    # 测试下载
    test_url = "https://www.douyin.com/video/7123456789012345678"
    try:
        result = downloader.download(test_url)
        print(f"✅ 下载成功: {result.file_path}")
    except Exception as e:
        print(f"❌ 下载失败: {e}")