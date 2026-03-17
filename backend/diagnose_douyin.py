#!/usr/bin/env python3
"""
抖音下载问题诊断工具
用于检测抖音下载失败的根本原因
"""

import requests
import json
from app.downloaders.douyin_downloader import DouyinDownloader
from app.services.cookie_manager import CookieConfigManager

def test_network_connectivity():
    """测试网络连通性"""
    print("=" * 50)
    print("🌐 网络连通性测试")
    print("=" * 50)
    
    test_urls = [
        "https://www.douyin.com",
        "https://www.douyin.com/aweme/v1/web/aweme/detail/",
        "https://mssdk.bytedance.com/web/report",
    ]
    
    for url in test_urls:
        try:
            response = requests.get(url, timeout=10)
            print(f"✅ {url} - 状态码: {response.status_code}")
        except Exception as e:
            print(f"❌ {url} - 错误: {e}")

def test_cookie_configuration():
    """测试Cookie配置"""
    print("\n" + "=" * 50)
    print("🍪 Cookie配置测试")
    print("=" * 50)
    
    cfm = CookieConfigManager()
    douyin_cookie = cfm.get('douyin')
    
    if douyin_cookie:
        print(f"✅ 抖音Cookie已配置: {douyin_cookie[:50]}..." if len(douyin_cookie) > 50 else f"✅ 抖音Cookie: {douyin_cookie}")
    else:
        print("❌ 抖音Cookie未配置")
        print("💡 建议: 需要配置有效的抖音Cookie来绕过反爬机制")

def test_douyin_downloader():
    """测试抖音下载器基本功能"""
    print("\n" + "=" * 50)
    print("🔧 抖音下载器测试")
    print("=" * 50)
    
    try:
        downloader = DouyinDownloader()
        print("✅ 抖音下载器初始化成功")
        
        # 测试视频ID提取
        test_urls = [
            "https://www.douyin.com/video/7123456789012345678",
            "https://v.douyin.com/iJhyMJTf/",
            "7.43 11/16 gba:/ j@P.xS 测试分享文本 https://v.douyin.com/test123/ 复制此链接"
        ]
        
        for url in test_urls:
            try:
                video_id = downloader.extract_video_id(url)
                print(f"✅ 提取视频ID成功: {url[:50]}... -> {video_id}")
            except Exception as e:
                print(f"❌ 提取视频ID失败: {url[:50]}... -> {e}")
                
    except Exception as e:
        print(f"❌ 抖音下载器初始化失败: {e}")

def test_mstoken_generation():
    """测试msToken生成"""
    print("\n" + "=" * 50)
    print("🔑 msToken生成测试")
    print("=" * 50)
    
    try:
        downloader = DouyinDownloader()
        token = downloader.gen_real_msToken()
        print(f"✅ msToken生成成功: {token[:20]}...{token[-20:]}")
    except Exception as e:
        print(f"❌ msToken生成失败: {e}")

def analyze_douyin_issues():
    """分析抖音下载问题"""
    print("\n" + "=" * 50)
    print("📊 问题分析与建议")
    print("=" * 50)
    
    recommendations = [
        "🔧 确保网络可以访问抖音服务器",
        "🍪 配置有效的抖音Cookie (从浏览器获取)",
        "🔄 更新User-Agent和请求头信息",
        "⏰ 使用最新有效的抖音视频链接进行测试",
        "🔐 检查ABogus算法是否需要更新",
        "🚫 抖音可能已升级反爬机制，需要更新爬取策略"
    ]
    
    print("建议检查以下方面:")
    for rec in recommendations:
        print(f"  {rec}")

def main():
    """主诊断流程"""
    print("🔍 抖音下载问题诊断工具")
    print("版本: 1.0")
    print("目的: 诊断抖音视频下载失败的原因\n")
    
    try:
        test_network_connectivity()
        test_cookie_configuration()
        test_douyin_downloader()
        test_mstoken_generation()
        analyze_douyin_issues()
        
    except Exception as e:
        print(f"❌ 诊断过程出错: {e}")
    
    print("\n" + "=" * 50)
    print("🎯 诊断完成")
    print("=" * 50)
    
    print("\n💡 如果问题持续存在，可能的原因:")
    print("  1. 抖音API已更新，需要更新下载器代码")
    print("  2. 需要更新签名算法和请求参数")
    print("  3. 需要使用代理或更换IP")
    print("  4. 抖音加强了反爬机制")

if __name__ == "__main__":
    main()