"""
智能抖音下载器
尝试多种下载方式，自动fallback到可用方案
"""

import os
import tempfile
from typing import Union, Optional

from app.downloaders.base import Downloader
from app.downloaders.douyin_downloader import DouyinDownloader
from app.downloaders.douyin_improved import DouyinImprovedDownloader
from app.enmus.note_enums import DownloadQuality
from app.models.audio_model import AudioDownloadResult
from app.utils.path_helper import get_data_dir
from app.services.cookie_manager import CookieConfigManager

class SmartDouyinDownloader(Downloader):
    """智能抖音下载器"""
    
    def __init__(self):
        super().__init__()
        self.platform = "douyin"
        self.original_downloader = DouyinDownloader()
        self.improved_downloader = DouyinImprovedDownloader()
        self.cookie_manager = CookieConfigManager()
    
    def has_cookie_configured(self) -> bool:
        """检查是否配置了Cookie"""
        cookie = self.cookie_manager.get('douyin')
        return bool(cookie and len(cookie.strip()) > 10)
    
    def check_yt_dlp_available(self) -> bool:
        """检查yt-dlp Python包是否可用"""
        try:
            import yt_dlp
            return True
        except ImportError:
            return False
    
    def try_improved_downloader(self, video_url: str, output_dir: str, quality: DownloadQuality) -> AudioDownloadResult:
        """尝试使用改进版下载器"""
        try:
            print("🔄 尝试改进版抖音下载器...")
            return self.improved_downloader.download(video_url, output_dir, quality)
        except Exception as e:
            print(f"❌ 改进版下载器失败: {e}")
            raise
    
    def try_original_downloader(self, video_url: str, output_dir: str, quality: DownloadQuality) -> AudioDownloadResult:
        """尝试使用原生下载器"""
        try:
            print("🔄 尝试原生抖音下载器...")
            return self.original_downloader.download(video_url, output_dir, quality)
        except Exception as e:
            print(f"❌ 原生下载器失败: {e}")
            raise
    
    def try_yt_dlp_downloader(self, video_url: str, output_dir: str) -> AudioDownloadResult:
        """尝试使用yt-dlp下载器（Python API）"""
        try:
            print("🔄 尝试yt-dlp下载器...")
            
            # 导入yt-dlp Python API
            import yt_dlp
            
            output_template = os.path.join(output_dir, "%(id)s.%(ext)s")
            
            # yt-dlp配置，针对抖音平台优化
            ydl_opts = {
                'format': 'bestaudio[ext=m4a]/bestaudio/best',
                'outtmpl': output_template,
                'noplaylist': True,
                'quiet': False,
                # 抖音特殊配置
                'extractor_args': {
                    'douyin': {
                        'use_mobile_ua': True,  # 使用移动端UA
                    }
                },
            }
            
            # 如果有Cookie，添加Cookie配置
            cookie = self.cookie_manager.get('douyin')
            if cookie:
                # 创建临时Cookie文件
                with tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False) as cookie_file:
                    self._create_cookie_file(cookie, cookie_file.name)
                    ydl_opts['cookiefile'] = cookie_file.name
            
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(video_url, download=True)
                
                video_id = info.get("id")
                title = info.get("title", "未知标题")
                duration = info.get("duration", 0)
                cover_url = info.get("thumbnail", "")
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
                    raw_info={
                        'tags': ' '.join(tags).strip() if tags else '',
                        'source': 'yt-dlp',
                        'original_url': video_url,
                        'downloader': 'smart_yt_dlp'
                    },
                    video_path=None
                )
                    
        except ImportError:
            raise Exception("yt-dlp Python包未安装")
        except Exception as e:
            print(f"❌ yt-dlp下载器失败: {e}")
            raise
    
    def _create_cookie_file(self, cookie_string: str, cookie_file_path: str):
        """创建Cookie文件供yt-dlp使用"""
        try:
            # 将Cookie字符串转换为yt-dlp格式
            with open(cookie_file_path, 'w') as f:
                f.write("# Netscape HTTP Cookie File\n")
                # 这是简化版本，实际应该解析Cookie字符串
                # 对于抖音，通常需要sessionid等关键Cookie
                for cookie_pair in cookie_string.split(';'):
                    if '=' in cookie_pair:
                        name, value = cookie_pair.split('=', 1)
                        name = name.strip()
                        value = value.strip()
                        f.write(f".douyin.com\tTRUE\t/\tFALSE\t0\t{name}\t{value}\n")
        except Exception as e:
            print(f"创建Cookie文件失败: {e}")
    
    def download(
        self,
        video_url: str,
        output_dir: Union[str, None] = None,
        quality: DownloadQuality = "fast",
        need_video: Optional[bool] = False
    ) -> AudioDownloadResult:
        """智能下载音频（尝试多种方案）"""
        
        print(f"🎯 智能抖音下载器启动: {video_url}")
        
        if output_dir is None:
            output_dir = get_data_dir()
        if not output_dir:
            output_dir = self.cache_data
        
        os.makedirs(output_dir, exist_ok=True)
        
        errors = []
        
        # 方案1: 优先尝试yt-dlp（如果有cookie配置）
        if self.has_cookie_configured() and self.check_yt_dlp_available():
            try:
                return self.try_yt_dlp_downloader(video_url, output_dir)
            except Exception as e:
                errors.append(f"yt-dlp下载器: {str(e)}")
        elif not self.check_yt_dlp_available():
            errors.append("yt-dlp下载器: 不可用")
        else:
            errors.append("yt-dlp下载器: 缺少Cookie配置")
        
        # 方案2: 尝试改进版下载器
        try:
            return self.try_improved_downloader(video_url, output_dir, quality)
        except Exception as e:
            errors.append(f"改进版下载器: {str(e)}")
        
        # 方案3: fallback到原生下载器
        try:
            return self.try_original_downloader(video_url, output_dir, quality)
        except Exception as e:
            errors.append(f"原生下载器: {str(e)}")
        
        # 所有方案都失败了，提供详细的错误信息
        error_message = self._generate_helpful_error_message(errors)
        raise ValueError(error_message)
    
    def _generate_helpful_error_message(self, errors: list) -> str:
        """生成有用的错误信息和建议"""
        has_cookie = self.has_cookie_configured()
        
        message = "🚫 所有抖音下载方案都失败了！\n\n"
        message += "📋 失败详情:\n"
        
        for i, error in enumerate(errors, 1):
            message += f"  {i}. {error}\n"
        
        message += "\n💡 解决建议:\n"
        
        if not has_cookie:
            message += "  🍪 首要问题: 未配置抖音Cookie\n"
            message += "     - 运行: python setup_douyin_cookie.py\n"
            message += "     - 从浏览器复制有效的抖音Cookie\n\n"
        
        message += "  🔧 其他解决方案:\n"
        message += "     - 确保使用最新有效的抖音链接\n"
        message += "     - 检查网络连接\n"
        message += "     - 尝试使用不同的视频链接\n"
        message += "     - 考虑使用其他平台的视频\n"
        
        return message
    
    def download_video(
        self,
        video_url: str,
        output_dir: Union[str, None] = None,
    ) -> str:
        """
        智能下载视频（优先使用yt-dlp）
        """
        print(f"🎥 智能抖音视频下载器启动: {video_url}")
        
        if output_dir is None:
            output_dir = get_data_dir()
        if not output_dir:
            output_dir = self.cache_data
        
        os.makedirs(output_dir, exist_ok=True)
        
        errors = []
        
        # 方案1: 优先尝试yt-dlp（如果可用）
        if self.check_yt_dlp_available():
            try:
                return self._download_video_with_yt_dlp(video_url, output_dir)
            except Exception as e:
                errors.append(f"yt-dlp视频下载器: {str(e)}")
        else:
            errors.append("yt-dlp视频下载器: 不可用")
        
        # 方案2: fallback到原生下载器
        try:
            return self.original_downloader.download_video(video_url, output_dir)
        except Exception as e:
            errors.append(f"原生视频下载器: {str(e)}")
        
        # 所有方案都失败了
        error_message = f"🚫 所有抖音视频下载方案都失败了！\n失败详情: {'; '.join(errors)}"
        raise ValueError(error_message)
    
    def _download_video_with_yt_dlp(self, video_url: str, output_dir: str) -> str:
        """使用yt-dlp下载视频"""
        try:
            import yt_dlp
            
            output_template = os.path.join(output_dir, "%(id)s.%(ext)s")
            
            ydl_opts = {
                'format': 'bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]',
                'outtmpl': output_template,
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
            
            # 如果有Cookie，添加Cookie配置
            cookie = self.cookie_manager.get('douyin')
            if cookie:
                with tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False) as cookie_file:
                    self._create_cookie_file(cookie, cookie_file.name)
                    ydl_opts['cookiefile'] = cookie_file.name
            
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(video_url, download=True)
                video_id = info.get("id")
                video_path = os.path.join(output_dir, f"{video_id}.mp4")

            if not os.path.exists(video_path):
                raise FileNotFoundError(f"视频文件未找到: {video_path}")

            return video_path
            
        except ImportError:
            raise Exception("yt-dlp Python包未安装")
        except Exception as e:
            print(f"❌ yt-dlp视频下载失败: {e}")
            raise

# 使用智能下载器替换原有的抖音下载器
def get_smart_douyin_downloader():
    """获取智能抖音下载器实例"""
    return SmartDouyinDownloader()

if __name__ == "__main__":
    # 测试智能下载器
    downloader = SmartDouyinDownloader()
    
    print("🧪 测试智能抖音下载器")
    print(f"Cookie配置状态: {'✅ 已配置' if downloader.has_cookie_configured() else '❌ 未配置'}")
    print(f"yt-dlp可用性: {'✅ 可用' if downloader.check_yt_dlp_available() else '❌ 不可用'}")
    
    # 测试下载（使用测试URL）
    test_url = "https://www.douyin.com/video/7123456789012345678"
    try:
        result = downloader.download(test_url)
        print(f"✅ 下载成功: {result.file_path}")
    except Exception as e:
        print(f"测试结果: {e}")