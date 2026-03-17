#!/usr/bin/env python3
"""
抖音Cookie配置工具
用于设置有效的抖音Cookie来绕过反爬机制
"""

from app.services.cookie_manager import CookieConfigManager

def setup_douyin_cookie():
    """设置抖音Cookie"""
    print("🍪 抖音Cookie配置工具")
    print("=" * 50)
    
    print("\n📝 获取抖音Cookie的步骤:")
    print("1. 打开Chrome浏览器")
    print("2. 访问 https://www.douyin.com")
    print("3. 登录你的抖音账号")
    print("4. 按F12打开开发者工具")
    print("5. 点击Network标签")
    print("6. 刷新页面")
    print("7. 找到任意请求，查看Request Headers")
    print("8. 复制Cookie字段的完整值")
    
    print("\n" + "-" * 50)
    cookie = input("请粘贴完整的Cookie值: ").strip()
    
    if not cookie:
        print("❌ Cookie不能为空")
        return False
    
    # 验证Cookie格式
    if "sessionid" not in cookie.lower() and "sid_tt" not in cookie.lower():
        print("⚠️  警告: Cookie可能不完整，缺少关键字段")
        confirm = input("是否继续？(y/N): ").strip().lower()
        if confirm != 'y':
            return False
    
    try:
        cfm = CookieConfigManager()
        cfm.set('douyin', cookie)
        print("✅ 抖音Cookie配置成功!")
        
        # 验证配置
        saved_cookie = cfm.get('douyin')
        if saved_cookie == cookie:
            print("✅ Cookie验证通过!")
            return True
        else:
            print("❌ Cookie验证失败!")
            return False
            
    except Exception as e:
        print(f"❌ 配置失败: {e}")
        return False

def show_cookie_status():
    """显示当前Cookie状态"""
    try:
        cfm = CookieConfigManager()
        cookie = cfm.get('douyin')
        
        if cookie:
            print(f"✅ 已配置抖音Cookie (长度: {len(cookie)})")
            print(f"前50字符: {cookie[:50]}...")
        else:
            print("❌ 未配置抖音Cookie")
    except Exception as e:
        print(f"❌ 获取Cookie状态失败: {e}")

def main():
    """主函数"""
    print("当前Cookie状态:")
    show_cookie_status()
    
    print("\n选择操作:")
    print("1. 配置新的Cookie")
    print("2. 查看当前Cookie")
    print("3. 删除Cookie")
    print("4. 退出")
    
    choice = input("\n请选择 (1-4): ").strip()
    
    if choice == '1':
        setup_douyin_cookie()
    elif choice == '2':
        show_cookie_status()
    elif choice == '3':
        try:
            cfm = CookieConfigManager()
            cfm.delete('douyin')
            print("✅ Cookie已删除")
        except Exception as e:
            print(f"❌ 删除失败: {e}")
    elif choice == '4':
        print("👋 再见!")
    else:
        print("❌ 无效选择")

if __name__ == "__main__":
    main()