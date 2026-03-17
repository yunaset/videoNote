#!/usr/bin/env python3
"""
使用示例
"""
import asyncio
from config import Config
from downloader import XHSVideoDownloader


async def example_single_download():
    """单个视频下载示例"""
    print("=== 单个视频下载示例 ===")
    
    # 示例链接（请替换为真实链接）
    video_url = "https://www.xiaohongshu.com/explore/your_video_id_here"
    
    # 创建配置（可选：自定义配置）
    config = Config()
    config.set("download_path", "./downloads")
    config.set("file_name_format", "{author}_{title}")
    
    # 下载视频
    async with XHSVideoDownloader(config) as downloader:
        success = await downloader.download_from_url(video_url)
        if success:
            print("✅ 下载成功!")
        else:
            print("❌ 下载失败!")


async def example_batch_download():
    """批量下载示例"""
    print("=== 批量下载示例 ===")
    
    # 示例链接列表
    video_urls = [
        "https://www.xiaohongshu.com/explore/video_id_1",
        "https://www.xiaohongshu.com/explore/video_id_2", 
        "https://xhslink.com/share_code_3",
    ]
    
    async with XHSVideoDownloader() as downloader:
        results = await downloader.download_multiple(video_urls)
        success_count = sum(results)
        print(f"批量下载完成: {success_count}/{len(video_urls)} 成功")


async def example_custom_config():
    """自定义配置示例"""
    print("=== 自定义配置示例 ===")
    
    # 创建自定义配置
    config = Config()
    
    # 设置下载目录
    config.set("download_path", "./my_videos")
    
    # 设置文件名格式
    config.set("file_name_format", "{publish_time}_{author}_{title}")
    
    # 设置代理（如果需要）
    # config.set("proxy", "http://127.0.0.1:7890")
    
    # 设置Cookie（如果需要）
    # config.set("cookie", "your_cookie_here")
    
    # 设置超时时间
    config.set("timeout", 60)
    
    # 设置下载块大小
    config.set("chunk_size", 16384)
    
    print("配置设置完成:")
    print(f"  下载目录: {config.get('download_path')}")
    print(f"  文件名格式: {config.get('file_name_format')}")
    print(f"  超时时间: {config.get('timeout')}秒")


async def example_get_video_info():
    """获取视频信息示例"""
    print("=== 获取视频信息示例 ===")
    
    video_url = "https://www.xiaohongshu.com/explore/your_video_id_here"
    
    async with XHSVideoDownloader() as downloader:
        # 提取视频ID
        video_id = downloader.extract_video_id(video_url)
        if not video_id:
            print("❌ 无效的视频链接")
            return
        
        # 获取视频信息
        video_info = await downloader.get_video_info(video_id)
        if video_info:
            print("📹 视频信息:")
            print(f"  标题: {video_info.get('title', 'N/A')}")
            print(f"  作者: {video_info.get('author', 'N/A')}")
            print(f"  描述: {video_info.get('desc', 'N/A')}")
            print(f"  发布时间: {video_info.get('publish_time', 'N/A')}")
            print(f"  视频地址: {'✅ 已获取' if video_info.get('video_url') else '❌ 未获取'}")
        else:
            print("❌ 获取视频信息失败")


if __name__ == "__main__":
    # 运行示例
    print("🎬 小红书视频下载器使用示例")
    print("-" * 40)
    
    # 取消注释来运行对应的示例
    
    # asyncio.run(example_single_download())
    # asyncio.run(example_batch_download())
    asyncio.run(example_custom_config())
    # asyncio.run(example_get_video_info())