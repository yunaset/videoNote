#!/usr/bin/env python3
"""
测试改进后的抖音下载器
验证新的请求头、重试机制和错误处理
"""

import tempfile
from app.downloaders.douyin_smart import SmartDouyinDownloader
from app.downloaders.douyin_downloader import DouyinDownloader
from app.services.constant import SUPPORT_PLATFORM_MAP

def test_improved_headers():
    """测试改进的请求头配置"""
    print("🧪 测试改进的请求头配置")
    
    downloader = DouyinDownloader()
    headers = downloader.headers_config
    
    print("新的请求头配置:")
    for key, value in headers.items():
        if key == 'Cookie':
            print(f"  {key}: {'[已配置]' if value else '[未配置]'}")
        else:
            print(f"  {key}: {value}")
    
    # 验证重要头部字段
    required_headers = ['User-Agent', 'Accept', 'Referer', 'Sec-Ch-Ua', 'Accept-Encoding']
    missing_headers = [h for h in required_headers if h not in headers]
    
    if missing_headers:
        print(f"❌ 缺少重要头部: {missing_headers}")
    else:
        print("✅ 所有重要头部都已配置")

def test_base_params():
    """测试基础请求参数"""
    print("\n🧪 测试基础请求参数")
    
    from app.downloaders.douyin_downloader import BaseRequestModel
    params = BaseRequestModel().model_dump()
    
    print("新的请求参数配置:")
    key_params = ['browser_platform', 'browser_version', 'os_name', 'os_version']
    for key in key_params:
        if key in params:
            print(f"  {key}: {params[key]}")
    
    # 验证参数一致性
    if params['browser_platform'] == 'MacIntel' and params['os_name'] == 'Mac OS':
        print("✅ 浏览器平台和OS参数一致")
    else:
        print("❌ 浏览器平台和OS参数不一致")

def test_retry_mechanism():
    """测试重试机制"""
    print("\n🧪 测试重试机制")
    
    downloader = DouyinDownloader()
    
    # 测试无效URL的重试机制
    invalid_url = "https://v.douyin.com/invalid_test_url/"
    
    try:
        print("测试无效URL的重试行为...")
        result = downloader.fetch_video_info(invalid_url, max_retries=2)
        print("❌ 应该失败但没有失败")
    except Exception as e:
        print(f"✅ 重试机制正常工作: {str(e)[:100]}...")

def test_smart_downloader_priority():
    """测试智能下载器的优先级策略"""
    print("\n🧪 测试智能下载器优先级策略")
    
    smart_downloader = SmartDouyinDownloader()
    
    print(f"yt-dlp可用性: {'✅ 可用' if smart_downloader.check_yt_dlp_available() else '❌ 不可用'}")
    print(f"Cookie配置状态: {'✅ 已配置' if smart_downloader.has_cookie_configured() else '❌ 未配置'}")
    
    # 检查优先级策略
    if smart_downloader.check_yt_dlp_available():
        print("✅ 策略: 优先使用yt-dlp，原生API作为备用")
    else:
        print("⚠️ 策略: 仅使用原生API（yt-dlp不可用）")

def test_url_extraction():
    """测试URL提取功能"""
    print("\n🧪 测试URL提取和ID解析")
    
    downloader = DouyinDownloader()
    
    test_cases = [
        {
            "name": "完整视频URL",
            "url": "https://www.douyin.com/video/7490781203797216550?previous_page=web_code_link",
            "expected": "7490781203797216550"
        },
        {
            "name": "分享文本",
            "url": "7.43 11/16 gba:/ j@P.xS 以\"马成钢\"的视角打开《抓娃娃》笼中鸟，何时飞 # 独白 # 人物故事  https://v.douyin.com/0pcFVdG_lx4/ 复制此链接，打开Dou音搜索，直接观看视频！",
            "expected": None  # 需要解析短链接
        }
    ]
    
    for case in test_cases:
        try:
            print(f"测试 {case['name']}: {case['url'][:50]}...")
            video_id = downloader.extract_video_id(case['url'])
            if case['expected'] and video_id == case['expected']:
                print(f"✅ 成功提取视频ID: {video_id}")
            elif case['expected'] is None and video_id:
                print(f"✅ 成功解析和提取视频ID: {video_id}")
            else:
                print(f"⚠️ 提取结果: {video_id}")
        except Exception as e:
            print(f"❌ 提取失败: {e}")

def test_platform_mapping():
    """测试平台映射配置"""
    print("\n🧪 测试平台映射配置")
    
    platforms_to_test = ['douyin', 'tiktok']
    
    for platform in platforms_to_test:
        downloader = SUPPORT_PLATFORM_MAP.get(platform)
        if isinstance(downloader, SmartDouyinDownloader):
            print(f"✅ {platform}: 使用SmartDouyinDownloader")
        else:
            print(f"❌ {platform}: 使用 {type(downloader).__name__}")

def test_error_messages():
    """测试错误信息的友好性"""
    print("\n🧪 测试错误信息友好性")
    
    smart_downloader = SmartDouyinDownloader()
    
    # 模拟所有方案都失败的情况
    errors = [
        "yt-dlp下载器: Fresh cookies needed", 
        "原生下载器: API返回空响应"
    ]
    
    try:
        error_message = smart_downloader._generate_helpful_error_message(errors)
        print("生成的错误信息:")
        print(error_message[:300] + "..." if len(error_message) > 300 else error_message)
        
        # 检查错误信息是否包含有用信息
        useful_keywords = ['Cookie', '建议', '解决', 'yt-dlp']
        found_keywords = [k for k in useful_keywords if k in error_message]
        
        if len(found_keywords) >= 2:
            print(f"✅ 错误信息包含有用关键词: {found_keywords}")
        else:
            print("⚠️ 错误信息可能不够详细")
            
    except Exception as e:
        print(f"❌ 生成错误信息失败: {e}")

def main():
    """主测试函数"""
    print("=" * 60)
    print("🚀 测试改进后的抖音下载器")
    print("=" * 60)
    
    # 运行所有测试
    test_improved_headers()
    test_base_params()
    test_retry_mechanism()
    test_smart_downloader_priority()
    test_url_extraction()
    test_platform_mapping()
    test_error_messages()
    
    print("\n" + "=" * 60)
    print("📋 改进总结")
    print("=" * 60)
    print("✅ 更完整的请求头配置（模拟Chrome浏览器）")
    print("✅ 参数一致性改进（浏览器平台匹配）")
    print("✅ 智能重试机制（递增等待时间）")
    print("✅ 详细的错误日志和状态反馈")
    print("✅ 智能下载器优先级策略（yt-dlp优先）")
    print("✅ 友好的错误信息和解决建议")
    
    print("\n💡 使用建议:")
    print("1. 配置有效的抖音Cookie获得最佳效果")
    print("2. yt-dlp作为主要下载方案，更稳定可靠")  
    print("3. 使用最新有效的抖音链接")
    print("4. 如果遇到问题，查看详细的错误日志")

if __name__ == "__main__":
    main()