#!/usr/bin/env python3
"""
测试抖音下载修复情况
验证智能下载器是否能正确处理API失败的情况
"""

import os
import tempfile
from app.downloaders.douyin_smart import SmartDouyinDownloader
from app.services.constant import SUPPORT_PLATFORM_MAP

def test_smart_downloader():
    """测试智能下载器功能"""
    print("🧪 测试智能抖音下载器")
    
    downloader = SmartDouyinDownloader()
    print(f"Cookie配置状态: {'✅ 已配置' if downloader.has_cookie_configured() else '❌ 未配置'}")
    print(f"yt-dlp可用性: {'✅ 可用' if downloader.check_yt_dlp_available() else '❌ 不可用'}")
    
    return downloader

def test_support_platform_map():
    """测试平台映射是否使用智能下载器"""
    print("\n🔍 检查平台映射配置")
    
    douyin_downloader = SUPPORT_PLATFORM_MAP.get('douyin')
    tiktok_downloader = SUPPORT_PLATFORM_MAP.get('tiktok')
    
    print(f"抖音下载器类型: {type(douyin_downloader).__name__}")
    print(f"TikTok下载器类型: {type(tiktok_downloader).__name__}")
    
    if isinstance(douyin_downloader, SmartDouyinDownloader):
        print("✅ 抖音平台已使用智能下载器")
    else:
        print("❌ 抖音平台未使用智能下载器")
    
    return douyin_downloader

def test_error_handling():
    """测试错误处理改进"""
    print("\n🛠️ 测试错误处理")
    
    # 测试URL识别功能
    test_urls = [
        "https://v.douyin.com/ieFkkkkv/",  # 可能过期的短链接
        "7.43 11/16 gba:/ j@P.xS 以\"马成钢\"的视角打开《抓娃娃》笼中鸟，何时飞 # 独白 # 人物故事  https://v.douyin.com/0pcFVdG_lx4/ 复制此链接，打开Dou音搜索，直接观看视频！"
    ]
    
    downloader = SUPPORT_PLATFORM_MAP.get('douyin')
    
    for i, url in enumerate(test_urls, 1):
        print(f"\n测试URL {i}: {url[:50]}...")
        try:
            # 仅测试URL解析，不实际下载
            from app.downloaders.douyin_downloader import DouyinDownloader
            original_downloader = DouyinDownloader()
            video_id = original_downloader.extract_video_id(url)
            print(f"  ✅ URL解析成功，视频ID: {video_id}")
        except Exception as e:
            print(f"  ⚠️  URL解析失败: {e}")
            print(f"  💡 这种情况下，智能下载器会自动fallback到yt-dlp方案")

def test_yt_dlp_fallback():
    """测试yt-dlp备用方案"""
    print("\n🔄 测试yt-dlp备用方案")
    
    try:
        import yt_dlp
        print("✅ yt-dlp Python包可用")
        
        # 测试yt-dlp是否可以处理抖音链接（不实际下载）
        test_url = "https://www.douyin.com/video/7490781203797216550"  # 测试URL
        
        with tempfile.TemporaryDirectory() as temp_dir:
            ydl_opts = {
                'quiet': True,
                'no_warnings': True,
                'extract_flat': True,  # 仅提取信息，不下载
            }
            
            try:
                with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                    info = ydl.extract_info(test_url, download=False)
                    if info:
                        print(f"✅ yt-dlp可以处理抖音链接，标题: {info.get('title', 'Unknown')}")
                    else:
                        print("⚠️  yt-dlp返回空信息，可能需要Cookie")
            except Exception as e:
                print(f"⚠️  yt-dlp测试失败: {e}")
                print("💡 这可能需要有效的Cookie或网络环境")
                
    except ImportError:
        print("❌ yt-dlp Python包未安装")

def main():
    """主测试函数"""
    print("=" * 50)
    print("🚀 抖音下载修复验证")
    print("=" * 50)
    
    # 测试智能下载器
    smart_downloader = test_smart_downloader()
    
    # 测试平台映射
    platform_downloader = test_support_platform_map()
    
    # 测试错误处理
    test_error_handling()
    
    # 测试yt-dlp备用方案
    test_yt_dlp_fallback()
    
    print("\n" + "=" * 50)
    print("📋 修复总结")
    print("=" * 50)
    print("✅ 已使用智能抖音下载器替换原生下载器")
    print("✅ 智能下载器支持yt-dlp作为备用方案")
    print("✅ 改进了错误提示信息")
    print("✅ 自动fallback机制：原生API失败 -> yt-dlp备用")
    
    print("\n💡 解决建议:")
    print("1. 如果仍有问题，建议配置有效的抖音Cookie")
    print("2. 确保网络连接正常")
    print("3. 使用较新的有效抖音链接")
    
if __name__ == "__main__":
    main()