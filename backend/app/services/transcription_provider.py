"""
转录服务提供者实现
"""
import logging
from typing import Optional, List
from pathlib import Path

from app.core.interfaces import TranscriptionProvider
from app.transcriber.transcriber_provider import get_transcriber, _transcribers
from app.models.transcriber_model import TranscriptResult
from app.core.config import get_settings

logger = logging.getLogger(__name__)


class UniversalTranscriptionProvider(TranscriptionProvider):
    """通用转录服务提供者"""
    
    def __init__(self, transcriber_type: str = None, config=None):
        self.config = config or get_settings()
        self.transcriber_type = transcriber_type or self.config.transcriber_type.value
        self.logger = logger
        self._transcriber = None
    
    @property
    def name(self) -> str:
        return f"Transcriber-{self.transcriber_type}"
    
    @property
    def supported_formats(self) -> List[str]:
        """获取支持的音频格式"""
        return [
            ".wav", ".mp3", ".flac", ".m4a", ".aac", 
            ".ogg", ".wma", ".mp4", ".mkv", ".avi"
        ]
    
    def is_available(self) -> bool:
        """检查转录服务是否可用"""
        try:
            return self.transcriber_type in _transcribers
        except Exception as e:
            self.logger.error(f"检查转录服务可用性失败: {e}")
            return False
    
    def _get_transcriber(self):
        """获取转录器实例（懒加载）"""
        if self._transcriber is not None:
            return self._transcriber
        
        if self.transcriber_type not in _transcribers:
            raise Exception(f"不支持的转录器类型: {self.transcriber_type}")
        
        try:
            self._transcriber = get_transcriber(transcriber_type=self.transcriber_type)
            self.logger.info(f"创建转录器: {self.transcriber_type}")
            return self._transcriber
        except Exception as e:
            error_msg = f"创建转录器失败: {str(e)}"
            self.logger.error(error_msg)
            raise Exception(error_msg)
    
    def transcribe(
        self, 
        audio_path: str, 
        language: Optional[str] = None,
        task_id: Optional[str] = None
    ) -> TranscriptResult:
        """转录音频文件"""
        # 验证文件存在
        audio_file = Path(audio_path)
        if not audio_file.exists():
            raise FileNotFoundError(f"音频文件不存在: {audio_path}")
        
        # 验证文件格式
        if not self._is_supported_format(audio_path):
            raise ValueError(f"不支持的音频格式: {audio_file.suffix}")
        
        try:
            self.logger.info(f"开始转录音频: {audio_path}")
            
            transcriber = self._get_transcriber()
            
            # 调用转录器
            result = transcriber.transcript(
                file_path=audio_path,
                task_id=task_id
            )
            
            if not result or not result.full_text:
                raise Exception("转录结果为空")
            
            self.logger.info(f"转录完成: {len(result.full_text)} 字符")
            return result
            
        except Exception as e:
            error_msg = f"转录失败: {str(e)}"
            self.logger.error(error_msg)
            raise Exception(error_msg)
    
    def _is_supported_format(self, audio_path: str) -> bool:
        """检查是否为支持的音频格式"""
        file_ext = Path(audio_path).suffix.lower()
        return file_ext in self.supported_formats


class CachedTranscriptionProvider(UniversalTranscriptionProvider):
    """带缓存的转录服务提供者"""
    
    def __init__(self, transcriber_type: str = None, config=None, cache_provider=None):
        super().__init__(transcriber_type, config)
        self.cache_provider = cache_provider
        self.cache_ttl = 24 * 3600  # 24小时缓存
    
    def _generate_cache_key(self, audio_path: str) -> str:
        """生成缓存键"""
        import hashlib
        import os
        
        # 基于文件路径和修改时间生成键
        file_stat = os.stat(audio_path)
        cache_string = f"{audio_path}|{file_stat.st_mtime}|{file_stat.st_size}"
        
        return f"transcript:{hashlib.md5(cache_string.encode()).hexdigest()}"
    
    def transcribe(
        self, 
        audio_path: str, 
        language: Optional[str] = None,
        task_id: Optional[str] = None
    ) -> TranscriptResult:
        """转录音频文件（带缓存）"""
        # 如果没有缓存提供者，直接调用父类方法
        if not self.cache_provider:
            return super().transcribe(audio_path, language, task_id)
        
        # 生成缓存键
        cache_key = self._generate_cache_key(audio_path)
        
        # 尝试从缓存获取
        try:
            cached_result = self.cache_provider.get(cache_key)
            if cached_result:
                self.logger.info(f"使用转录缓存结果: {audio_path}")
                return TranscriptResult(**cached_result)
        except Exception as e:
            self.logger.warning(f"获取转录缓存失败: {e}")
        
        # 缓存未命中，执行转录
        result = super().transcribe(audio_path, language, task_id)
        
        # 保存到缓存
        try:
            self.cache_provider.set(
                cache_key, 
                result.__dict__, 
                ttl=self.cache_ttl
            )
            self.logger.debug("转录结果已缓存")
        except Exception as e:
            self.logger.warning(f"保存转录缓存失败: {e}")
        
        return result


class FileBasedTranscriptionCache:
    """基于文件的转录缓存"""
    
    def __init__(self, cache_dir: str = None, config=None):
        config = config or get_settings()
        self.cache_dir = Path(cache_dir or config.note_output_dir) / "transcript_cache"
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.logger = logger
    
    def get_cached_result(self, audio_path: str) -> Optional[TranscriptResult]:
        """获取缓存的转录结果"""
        try:
            cache_file = self._get_cache_file(audio_path)
            if cache_file.exists():
                import json
                from app.models.transcriber_model import TranscriptSegment
                
                with cache_file.open('r', encoding='utf-8') as f:
                    data = json.load(f)
                
                segments = [TranscriptSegment(**seg) for seg in data.get("segments", [])]
                result = TranscriptResult(
                    language=data["language"],
                    full_text=data["full_text"],
                    segments=segments
                )
                
                self.logger.info(f"使用文件转录缓存: {audio_path}")
                return result
        except Exception as e:
            self.logger.warning(f"读取转录缓存失败: {e}")
        
        return None
    
    def save_result(self, audio_path: str, result: TranscriptResult) -> None:
        """保存转录结果到缓存"""
        try:
            import json
            from dataclasses import asdict
            
            cache_file = self._get_cache_file(audio_path)
            
            with cache_file.open('w', encoding='utf-8') as f:
                json.dump(asdict(result), f, ensure_ascii=False, indent=2)
            
            self.logger.debug(f"转录结果已缓存: {cache_file}")
        except Exception as e:
            self.logger.warning(f"保存转录缓存失败: {e}")
    
    def _get_cache_file(self, audio_path: str) -> Path:
        """获取缓存文件路径"""
        import hashlib
        import os
        
        # 基于文件路径和修改时间生成文件名
        file_stat = os.stat(audio_path)
        cache_string = f"{audio_path}|{file_stat.st_mtime}|{file_stat.st_size}"
        hash_name = hashlib.md5(cache_string.encode()).hexdigest()
        
        return self.cache_dir / f"{hash_name}.transcript.json"


class TranscriptionProviderFactory:
    """转录提供者工厂"""
    
    @staticmethod
    def create_provider(
        transcriber_type: str = None,
        use_cache: bool = True,
        cache_provider=None,
        config=None
    ) -> TranscriptionProvider:
        """创建转录提供者实例"""
        if use_cache:
            if not cache_provider:
                # 使用文件缓存作为备选
                file_cache = FileBasedTranscriptionCache(config=config)
                
                class FileTranscriptionProvider(UniversalTranscriptionProvider):
                    def __init__(self, transcriber_type=None, config=None):
                        super().__init__(transcriber_type, config)
                        self.file_cache = file_cache
                    
                    def transcribe(self, audio_path: str, language=None, task_id=None):
                        # 尝试文件缓存
                        cached = self.file_cache.get_cached_result(audio_path)
                        if cached:
                            return cached
                        
                        # 执行转录
                        result = super().transcribe(audio_path, language, task_id)
                        
                        # 保存到文件缓存
                        self.file_cache.save_result(audio_path, result)
                        
                        return result
                
                return FileTranscriptionProvider(transcriber_type, config)
            else:
                return CachedTranscriptionProvider(transcriber_type, config, cache_provider)
        else:
            return UniversalTranscriptionProvider(transcriber_type, config)
    
    @staticmethod
    def create_default_provider(config=None) -> TranscriptionProvider:
        """创建默认转录提供者"""
        return TranscriptionProviderFactory.create_provider(config=config)


def create_transcription_provider(
    transcriber_type: str = None,
    use_cache: bool = True,
    cache_provider=None,
    config=None
) -> TranscriptionProvider:
    """便捷函数：创建转录提供者"""
    return TranscriptionProviderFactory.create_provider(
        transcriber_type, use_cache, cache_provider, config
    )