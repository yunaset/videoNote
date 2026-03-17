"""
小红书视频下载核心模块
"""
import asyncio
import re
from pathlib import Path
from typing import Dict, List, Optional, Union
from urllib.parse import urlparse, parse_qs

import aiofiles
import httpx
from rich.console import Console
from rich.progress import Progress, TaskID, BarColumn, TextColumn, TimeRemainingColumn

from config import Config


class XHSVideoDownloader:
    """小红书视频下载器"""
    
    def __init__(self, config: Config = None):
        self.config = config or Config()
        self.console = Console()
        self.client = None
        
        # 小红书链接匹配模式
        self.url_patterns = [
            r'https://www\.xiaohongshu\.com/explore/([a-zA-Z0-9]+)',
            r'https://www\.xiaohongshu\.com/discovery/item/([a-zA-Z0-9]+)',
            r'https://www\.xiaohongshu\.com/user/profile/[^/]+/([a-zA-Z0-9]+)',
            r'https://xhslink\.com/([a-zA-Z0-9]+)',
        ]
    
    async def __aenter__(self):
        """异步上下文管理器入口"""
        self.client = httpx.AsyncClient(
            headers=self.config.headers,
            timeout=self.config.get("timeout", 30),
            proxies=self.config.get("proxy"),
            follow_redirects=True,
        )
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """异步上下文管理器出口"""
        if self.client:
            await self.client.aclose()
    
    def extract_video_id(self, url: str) -> Optional[str]:
        """从URL中提取视频ID"""
        for pattern in self.url_patterns:
            match = re.search(pattern, url)
            if match:
                return match.group(1)
        return None
    
    async def get_video_info(self, video_id: str) -> Optional[Dict]:
        """获取视频信息"""
        try:
            # 构建API请求URL
            api_url = f"https://edith.xiaohongshu.com/api/sns/web/v1/feed"
            
            params = {
                "source_note_id": video_id,
                "image_formats": "jpg,webp,avif",
                "extra": '{"need_body_topic":"1"}',
                "xhsshare": "CopyLink",
                "appuid": "xhsiosapp",
                "apptime": "1640000000",
                "clientBuild": "67",
            }
            
            response = await self.client.get(api_url, params=params)
            
            if response.status_code != 200:
                self.console.print(f"[red]API请求失败: {response.status_code}[/red]")
                return None
            
            data = response.json()
            
            if not data.get("success"):
                self.console.print(f"[red]API返回错误: {data.get('msg', '未知错误')}[/red]")
                return None
            
            items = data.get("data", {}).get("items", [])
            if not items:
                self.console.print("[yellow]未找到视频数据[/yellow]")
                return None
            
            note_card = items[0].get("note_card")
            if not note_card:
                self.console.print("[yellow]视频数据格式异常[/yellow]")
                return None
            
            # 检查是否为视频类型
            if note_card.get("type") != "video":
                self.console.print("[yellow]该内容不是视频类型[/yellow]")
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
            self.console.print(f"[red]获取视频信息失败: {e}[/red]")
            return None
    
    def sanitize_filename(self, filename: str) -> str:
        """清理文件名中的非法字符"""
        illegal_chars = r'[<>:"/\\|?*]'
        filename = re.sub(illegal_chars, "_", filename)
        # 限制文件名长度
        if len(filename) > 100:
            filename = filename[:100] + "..."
        return filename.strip()
    
    def generate_filename(self, video_info: Dict) -> str:
        """生成文件名"""
        format_template = self.config.get("file_name_format", "{publish_time}_{author}_{title}")
        
        # 准备格式化参数
        format_params = {
            "title": self.sanitize_filename(video_info.get("title", "unknown")),
            "author": self.sanitize_filename(video_info.get("author", "unknown")),
            "author_id": video_info.get("author_id", ""),
            "publish_time": video_info.get("publish_time", "unknown"),
            "id": video_info.get("id", ""),
        }
        
        try:
            filename = format_template.format(**format_params)
        except KeyError:
            # 如果格式化失败，使用默认格式
            filename = f"{format_params['publish_time']}_{format_params['author']}_{format_params['title']}"
        
        return self.sanitize_filename(filename) + ".mp4"
    
    async def download_video(
        self, 
        video_url: str, 
        filepath: Path, 
        progress: Progress = None, 
        task_id: TaskID = None
    ) -> bool:
        """下载视频文件"""
        try:
            # 检查文件是否已存在
            if filepath.exists():
                self.console.print(f"[yellow]文件已存在，跳过下载: {filepath.name}[/yellow]")
                return True
            
            async with self.client.stream("GET", video_url) as response:
                if response.status_code != 200:
                    self.console.print(f"[red]下载请求失败: {response.status_code}[/red]")
                    return False
                
                total_size = int(response.headers.get("content-length", 0))
                
                if progress and task_id:
                    progress.update(task_id, total=total_size)
                
                # 确保目录存在
                filepath.parent.mkdir(parents=True, exist_ok=True)
                
                async with aiofiles.open(filepath, "wb") as f:
                    downloaded = 0
                    async for chunk in response.aiter_bytes(self.config.get("chunk_size", 8192)):
                        await f.write(chunk)
                        downloaded += len(chunk)
                        
                        if progress and task_id:
                            progress.update(task_id, advance=len(chunk))
                
                self.console.print(f"[green]✓ 下载完成: {filepath.name}[/green]")
                return True
                
        except Exception as e:
            self.console.print(f"[red]下载失败: {e}[/red]")
            # 删除不完整的文件
            if filepath.exists():
                filepath.unlink()
            return False
    
    async def download_from_url(self, url: str) -> bool:
        """从URL下载视频"""
        # 提取视频ID
        video_id = self.extract_video_id(url)
        if not video_id:
            self.console.print(f"[red]无效的小红书链接: {url}[/red]")
            return False
        
        self.console.print(f"[blue]正在获取视频信息...[/blue]")
        
        # 获取视频信息
        video_info = await self.get_video_info(video_id)
        if not video_info or not video_info.get("video_url"):
            self.console.print(f"[red]无法获取视频下载地址[/red]")
            return False
        
        # 显示视频信息
        self.console.print(f"[cyan]标题: {video_info['title']}[/cyan]")
        self.console.print(f"[cyan]作者: {video_info['author']}[/cyan]")
        
        # 生成文件名
        filename = self.generate_filename(video_info)
        filepath = self.config.download_path / filename
        
        # 下载视频
        with Progress(
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
            TimeRemainingColumn(),
            console=self.console
        ) as progress:
            task_id = progress.add_task(f"下载: {filename}", total=0)
            success = await self.download_video(
                video_info["video_url"], 
                filepath, 
                progress, 
                task_id
            )
        
        return success
    
    async def download_multiple(self, urls: List[str]) -> List[bool]:
        """批量下载视频"""
        self.console.print(f"[blue]准备下载 {len(urls)} 个视频...[/blue]")
        
        results = []
        for i, url in enumerate(urls, 1):
            self.console.print(f"\n[bold blue]=== {i}/{len(urls)} ===[/bold blue]")
            result = await self.download_from_url(url)
            results.append(result)
            
            # 添加延时避免请求过频
            if i < len(urls):
                await asyncio.sleep(2)
        
        success_count = sum(results)
        self.console.print(f"\n[green]下载完成！成功: {success_count}, 失败: {len(urls) - success_count}[/green]")
        
        return results