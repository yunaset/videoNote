# 小红书视频下载器

一个专门用于下载小红书（XiaoHongShu）视频的Python工具，简洁高效，专注于视频下载功能。

## ✨ 特性

- 🎬 **专注视频下载**: 专门针对小红书视频内容
- 🚀 **异步高效**: 使用异步编程，下载速度快
- 📱 **多种链接支持**: 支持各种小红书链接格式
- 📋 **剪贴板支持**: 直接从剪贴板读取链接
- 📂 **批量下载**: 支持一次下载多个视频
- 🎨 **美观界面**: 使用Rich库提供精美的命令行界面
- ⚙️ **灵活配置**: 支持自定义下载路径、文件命名等
- 📊 **进度显示**: 实时显示下载进度

## 🔗 支持的链接格式

- `https://www.xiaohongshu.com/explore/视频ID`
- `https://www.xiaohongshu.com/discovery/item/视频ID`  
- `https://www.xiaohongshu.com/user/profile/用户ID/视频ID`
- `https://xhslink.com/分享码`

## 📦 安装

### 从源码安装

```bash
# 克隆项目
git clone <repository-url>
cd xhs-video-downloader

# 安装依赖
pip install -r requirements.txt
```

### 环境要求

- Python >= 3.10
- 网络连接

## 🚀 使用方法

### 命令行使用

```bash
# 下载单个视频
python main.py -u "https://www.xiaohongshu.com/explore/视频ID"

# 从剪贴板读取链接下载
python main.py -c

# 从文件批量下载
python main.py -U urls.txt

# 指定下载目录
python main.py -u "视频链接" -o "./我的视频"

# 交互模式（直接运行）
python main.py
```

### 命令行参数

| 参数 | 简写 | 说明 |
|------|------|------|
| `--url` | `-u` | 单个视频链接 |
| `--urls` | `-U` | 包含多个链接的文本文件 |
| `--clipboard` | `-c` | 从剪贴板读取链接 |
| `--output` | `-o` | 指定下载目录 |
| `--config` | | 配置文件路径（默认：config.json） |
| `--version` | | 显示版本信息 |
| `--help` | | 显示帮助信息 |

### 编程调用

```python
import asyncio
from config import Config
from downloader import XHSVideoDownloader

async def download_video():
    # 配置下载器
    config = Config()
    config.set("download_path", "./downloads")
    config.set("file_name_format", "{author}_{title}")
    
    # 下载视频
    async with XHSVideoDownloader(config) as downloader:
        success = await downloader.download_from_url("视频链接")
        return success

# 运行下载
asyncio.run(download_video())
```

## ⚙️ 配置说明

程序会自动生成 `config.json` 配置文件，你可以根据需要修改：

```json
{
  "download_path": "./downloads",
  "user_agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) ...",
  "timeout": 30,
  "chunk_size": 8192,
  "max_retries": 3,
  "file_name_format": "{publish_time}_{author}_{title}",
  "proxy": null,
  "cookie": ""
}
```

### 配置项说明

| 配置项 | 说明 | 默认值 |
|--------|------|--------|
| `download_path` | 下载目录 | `./downloads` |
| `user_agent` | 浏览器User-Agent | Chrome UA |
| `timeout` | 请求超时时间（秒） | `30` |
| `chunk_size` | 下载块大小（字节） | `8192` |
| `max_retries` | 最大重试次数 | `3` |
| `file_name_format` | 文件名格式 | `{publish_time}_{author}_{title}` |
| `proxy` | 代理设置 | `null` |
| `cookie` | 小红书Cookie | `""` |

### 文件名格式变量

- `{title}`: 视频标题
- `{author}`: 作者昵称
- `{author_id}`: 作者ID
- `{publish_time}`: 发布时间
- `{id}`: 视频ID

## 📝 使用示例

查看 `example.py` 文件了解更多使用示例：

```bash
python example.py
```

## 🛠️ 开发

### 项目结构

```
xhs-video-downloader/
├── main.py           # 主程序入口
├── config.py         # 配置管理
├── downloader.py     # 核心下载逻辑
├── utils.py          # 工具函数
├── example.py        # 使用示例
├── requirements.txt  # 依赖列表
├── pyproject.toml    # 项目配置
└── README.md         # 说明文档
```

### 核心模块

- **config.py**: 配置文件管理，支持JSON格式配置
- **downloader.py**: 主要下载逻辑，包含视频信息获取和文件下载
- **utils.py**: 工具函数，如链接提取、文件名处理等
- **main.py**: CLI入口，支持多种调用方式

## ❓ 常见问题

### Q: 下载失败怎么办？

A: 
1. 检查网络连接
2. 确认链接是否有效
3. 尝试设置代理（如果网络受限）
4. 检查是否需要Cookie（某些内容可能需要登录）

### Q: 如何设置代理？

A: 在配置文件中设置proxy字段：
```json
{
  "proxy": "http://127.0.0.1:7890"
}
```

### Q: 如何获取Cookie？

A:
1. 打开浏览器访问小红书网站
2. 按F12打开开发者工具
3. 在Network选项卡中找到请求
4. 复制Cookie值到配置文件

### Q: 支持哪些视频格式？

A: 程序会下载小红书提供的最高清晰度MP4格式视频。

## 📄 许可证

本项目采用 GPL-3.0 许可证。

## ⚠️ 免责声明

1. 本工具仅供学习和个人使用
2. 请遵守小红书的服务条款
3. 下载的内容请勿用于商业用途
4. 使用本工具产生的任何问题由使用者自行承担

## 🤝 贡献

欢迎提交Issue和Pull Request来改进这个项目！

## 📞 支持

如果你在使用过程中遇到问题，可以：

1. 查看本文档的常见问题部分
2. 提交Issue描述问题
3. 参考example.py中的示例代码