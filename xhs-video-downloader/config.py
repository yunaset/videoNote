"""
配置模块 - 管理下载器的配置参数
"""
import json
from pathlib import Path
from typing import Dict, Any


class Config:
    """配置管理类"""
    
    def __init__(self, config_file: str = "config.json"):
        self.config_file = Path(config_file)
        self.default_config = {
            "download_path": "./downloads",
            "user_agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "timeout": 30,
            "chunk_size": 8192,
            "max_retries": 3,
            "file_name_format": "{publish_time}_{author}_{title}",
            "proxy": None,
            "cookie": "",
        }
        self.config = self.load_config()
    
    def load_config(self) -> Dict[str, Any]:
        """加载配置文件"""
        if self.config_file.exists():
            try:
                with open(self.config_file, 'r', encoding='utf-8') as f:
                    user_config = json.load(f)
                # 合并默认配置和用户配置
                config = self.default_config.copy()
                config.update(user_config)
                return config
            except Exception as e:
                print(f"配置文件读取失败: {e}, 使用默认配置")
        
        # 创建默认配置文件
        self.save_config(self.default_config)
        return self.default_config.copy()
    
    def save_config(self, config: Dict[str, Any] = None) -> None:
        """保存配置文件"""
        if config is None:
            config = self.config
        
        try:
            with open(self.config_file, 'w', encoding='utf-8') as f:
                json.dump(config, f, indent=2, ensure_ascii=False)
        except Exception as e:
            print(f"配置文件保存失败: {e}")
    
    def get(self, key: str, default=None):
        """获取配置项"""
        return self.config.get(key, default)
    
    def set(self, key: str, value: Any) -> None:
        """设置配置项"""
        self.config[key] = value
        self.save_config()
    
    @property
    def download_path(self) -> Path:
        """下载路径"""
        path = Path(self.get("download_path"))
        path.mkdir(parents=True, exist_ok=True)
        return path
    
    @property
    def headers(self) -> Dict[str, str]:
        """请求头"""
        headers = {
            "User-Agent": self.get("user_agent"),
            "Accept": "*/*",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            "Accept-Encoding": "gzip, deflate, br",
            "Connection": "keep-alive",
            "Upgrade-Insecure-Requests": "1",
        }
        
        cookie = self.get("cookie")
        if cookie:
            headers["Cookie"] = cookie
            
        return headers