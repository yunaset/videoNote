#!/usr/bin/env python3
"""
测试运行器
运行所有测试并生成报告
"""
import sys
import subprocess
from pathlib import Path
import argparse


def run_tests(test_path="tests", verbose=False, coverage=False):
    """运行测试"""
    
    # 构建pytest命令
    cmd = ["python", "-m", "pytest"]
    
    if verbose:
        cmd.append("-v")
    
    if coverage:
        cmd.extend([
            "--cov=app",
            "--cov-report=html",
            "--cov-report=term-missing"
        ])
    
    # 添加测试路径
    cmd.append(test_path)
    
    print(f"运行测试命令: {' '.join(cmd)}")
    print("=" * 50)
    
    try:
        result = subprocess.run(cmd, check=False)
        return result.returncode
    except FileNotFoundError:
        print("错误: 未找到pytest。请安装: pip install pytest")
        return 1
    except Exception as e:
        print(f"运行测试时出错: {e}")
        return 1


def run_specific_tests():
    """运行特定类型的测试"""
    test_categories = {
        "url": "tests/test_url_patterns.py",
        "config": "tests/test_config.py",
        "downloader": "tests/test_downloader_factory.py",
        "orchestrator": "tests/test_note_orchestrator.py", 
        "integration": "tests/test_integration.py"
    }
    
    print("可用的测试类别:")
    for category, path in test_categories.items():
        print(f"  {category}: {path}")
    
    return test_categories


def main():
    """主函数"""
    parser = argparse.ArgumentParser(description="运行BiliNote后端测试")
    parser.add_argument(
        "--category", 
        choices=["url", "config", "downloader", "orchestrator", "integration", "all"],
        default="all",
        help="要运行的测试类别"
    )
    parser.add_argument("--verbose", "-v", action="store_true", help="详细输出")
    parser.add_argument("--coverage", "-c", action="store_true", help="生成覆盖率报告")
    parser.add_argument("--list", "-l", action="store_true", help="列出所有测试类别")
    
    args = parser.parse_args()
    
    if args.list:
        test_categories = run_specific_tests()
        return 0
    
    # 检查测试目录是否存在
    tests_dir = Path("tests")
    if not tests_dir.exists():
        print("错误: 测试目录不存在")
        return 1
    
    # 确定要运行的测试
    if args.category == "all":
        test_path = "tests"
    else:
        test_categories = run_specific_tests()
        test_path = test_categories.get(args.category)
        if not test_path:
            print(f"错误: 未知的测试类别: {args.category}")
            return 1
        
        if not Path(test_path).exists():
            print(f"错误: 测试文件不存在: {test_path}")
            return 1
    
    # 运行测试
    return_code = run_tests(test_path, args.verbose, args.coverage)
    
    if return_code == 0:
        print("\n✅ 所有测试通过!")
        if args.coverage:
            print("📊 覆盖率报告已生成到 htmlcov/ 目录")
    else:
        print(f"\n❌ 测试失败 (返回码: {return_code})")
    
    return return_code


if __name__ == "__main__":
    sys.exit(main())