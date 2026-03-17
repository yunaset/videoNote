#!/usr/bin/env python3
"""
小红书视频下载器 - 主程序入口
"""
import asyncio
import sys
from pathlib import Path

import click
from pyperclip import paste
from rich.console import Console

from config import Config
from downloader import XHSVideoDownloader
from utils import extract_urls_from_text, is_valid_xhs_url


console = Console()


@click.command()
@click.option(
    '--url', '-u',
    help='小红书视频链接'
)
@click.option(
    '--urls', '-U',
    help='包含多个链接的文本文件路径'
)
@click.option(
    '--clipboard', '-c',
    is_flag=True,
    help='从剪贴板读取链接'
)
@click.option(
    '--output', '-o',
    help='下载目录路径'
)
@click.option(
    '--config',
    default='config.json',
    help='配置文件路径'
)
@click.version_option(version='1.0.0')
def main(url, urls, clipboard, output, config):
    """
    小红书视频下载器
    
    支持单个链接下载、批量下载、剪贴板读取等功能
    """
    
    # 加载配置
    config_obj = Config(config)
    
    # 设置下载目录
    if output:
        config_obj.set('download_path', output)
    
    # 收集要下载的URLs
    url_list = []
    
    if url:
        # 单个URL
        if is_valid_xhs_url(url):
            url_list.append(url)
        else:
            console.print(f"[red]无效的小红书链接: {url}[/red]")
            sys.exit(1)
    
    elif urls:
        # 从文件读取URLs
        urls_file = Path(urls)
        if not urls_file.exists():
            console.print(f"[red]文件不存在: {urls}[/red]")
            sys.exit(1)
        
        try:
            content = urls_file.read_text(encoding='utf-8')
            extracted_urls = extract_urls_from_text(content)
            url_list.extend(extracted_urls)
        except Exception as e:
            console.print(f"[red]读取文件失败: {e}[/red]")
            sys.exit(1)
    
    elif clipboard:
        # 从剪贴板读取
        try:
            clipboard_content = paste()
            if not clipboard_content:
                console.print("[yellow]剪贴板为空[/yellow]")
                sys.exit(0)
            
            extracted_urls = extract_urls_from_text(clipboard_content)
            if not extracted_urls:
                console.print("[yellow]剪贴板中未找到有效的小红书链接[/yellow]")
                sys.exit(0)
            
            url_list.extend(extracted_urls)
            console.print(f"[green]从剪贴板提取到 {len(url_list)} 个链接[/green]")
            
        except Exception as e:
            console.print(f"[red]读取剪贴板失败: {e}[/red]")
            sys.exit(1)
    
    else:
        # 交互模式
        console.print("[bold blue]小红书视频下载器[/bold blue]")
        console.print("请输入小红书视频链接（支持多个链接，用空格或换行分隔）:")
        console.print("输入 'q' 退出")
        
        while True:
            try:
                user_input = input("> ").strip()
                if user_input.lower() == 'q':
                    sys.exit(0)
                
                if user_input:
                    extracted_urls = extract_urls_from_text(user_input)
                    if extracted_urls:
                        url_list.extend(extracted_urls)
                        break
                    else:
                        console.print("[yellow]未找到有效的小红书链接，请重新输入[/yellow]")
                
            except KeyboardInterrupt:
                console.print("\n[yellow]用户取消操作[/yellow]")
                sys.exit(0)
    
    if not url_list:
        console.print("[yellow]没有找到要下载的链接[/yellow]")
        sys.exit(0)
    
    # 去重
    url_list = list(set(url_list))
    
    # 开始下载
    asyncio.run(download_videos(url_list, config_obj))


async def download_videos(urls, config):
    """执行视频下载"""
    try:
        async with XHSVideoDownloader(config) as downloader:
            if len(urls) == 1:
                success = await downloader.download_from_url(urls[0])
                sys.exit(0 if success else 1)
            else:
                results = await downloader.download_multiple(urls)
                success_count = sum(results)
                console.print(f"\\n[bold]下载完成统计:[/bold]")
                console.print(f"  总数: {len(urls)}")
                console.print(f"  成功: [green]{success_count}[/green]")
                console.print(f"  失败: [red]{len(urls) - success_count}[/red]")
                
                sys.exit(0 if success_count > 0 else 1)
    
    except KeyboardInterrupt:
        console.print("\\n[yellow]下载被用户中断[/yellow]")
        sys.exit(1)
    except Exception as e:
        console.print(f"[red]下载过程中发生错误: {e}[/red]")
        sys.exit(1)


if __name__ == '__main__':
    main()