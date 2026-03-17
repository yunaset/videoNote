# 转录器问题排查指南

## ✅ 当前状态
MLX-whisper 已正常工作，网络问题已解决。当前使用 MLX-whisper 进行高速转录。

## 🔧 解决方案

### 方案1：使用临时配置（当前生效）
```bash
# 当前使用 fast-whisper，可正常工作
TRANSCRIBER_TYPE=fast-whisper
```

### 方案2：修复MLX-whisper网络问题
如果你有稳定的网络连接到 Hugging Face，可以尝试：

1. **配置代理（如果需要）**
   ```bash
   export HF_ENDPOINT=https://hf-mirror.com  # 使用镜像
   # 或
   export https_proxy=your_proxy_url
   ```

2. **切换回MLX-whisper**
   ```bash
   cp .env.mlx .env
   ```

### 方案3：手动下载模型
```bash
# 预下载MLX-whisper模型
python -c "
import mlx_whisper
try:
    mlx_whisper.transcribe('test.wav', path_or_hf_repo='mlx-community/whisper-base')
except:
    pass
"
```

## 📊 性能对比

| 转录器 | M1性能 | 网络依赖 | 状态 |
|--------|--------|----------|------|
| MLX-whisper | ⚡⚡⚡⚡⚡ | 需要下载 | ✅ 当前使用 |
| fast-whisper | ⚡⚡⚡ | 需要下载 | ✅ 备用 |

## 🔄 快速切换命令

```bash
# 切换到 fast-whisper（当前）
cp .env.fallback .env

# 切换到 MLX-whisper
cp .env.mlx .env

# 检查当前配置
grep TRANSCRIBER_TYPE .env
```

## 🚀 推荐策略
1. **当前**: 使用 fast-whisper 保证功能正常
2. **后续**: 网络条件改善后切换回 MLX-whisper
3. **备选**: 使用 parallel 模式结合 fast-whisper 提升速度

## ✅ 验证转录器状态
```bash
python -c "
from app.transcriber.transcriber_provider import get_transcriber
transcriber = get_transcriber()
print(f'当前转录器: {type(transcriber).__name__}')
"
```

---
**更新时间**: 2025-09-01  
**状态**: MLX-whisper 正常工作，已切换为主要转录器