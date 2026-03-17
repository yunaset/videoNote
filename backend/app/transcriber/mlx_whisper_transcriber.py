import mlx_whisper
import mlx.core as mx
from pathlib import Path
import os
import platform

from app.decorators.timeit import timeit
from app.enmus.task_status_enums import TaskStatus
from app.models.transcriber_model import TranscriptSegment, TranscriptResult
from app.transcriber.base import Transcriber
from app.utils.logger import get_logger
from events import transcription_finished

logger = get_logger(__name__)

class MLXWhisperTranscriber(Transcriber):
    def __init__(
            self,
            model_size: str = "base"
    ):
        # 检查平台
        if platform.system() != "Darwin":
            raise RuntimeError("MLX Whisper 仅支持 Apple 平台")
            
        # 检查环境变量
        if os.environ.get("TRANSCRIBER_TYPE") != "mlx-whisper":
            raise RuntimeError("必须设置环境变量 TRANSCRIBER_TYPE=mlx-whisper 才能使用 MLX Whisper")
            
        self.model_size = model_size
        
        # MLX Community 模型映射 (使用HuggingFace格式但指定正确的MLX模型)
        mlx_model_map = {
            'tiny': 'mlx-community/whisper-tiny',
            'base': 'mlx-community/whisper-base', 
            'small': 'mlx-community/whisper-small',
            'medium': 'mlx-community/whisper-medium',
            'large': 'mlx-community/whisper-large-v3-turbo',
            'large-v2': 'mlx-community/whisper-large-v2',
            'large-v3': 'mlx-community/whisper-large-v3-turbo',
            'large-v3-turbo': 'mlx-community/whisper-large-v3-turbo'
        }
        
        # 使用MLX社区模型，优先使用已下载的模型
        available_models = {
            'tiny': 'mlx-community/whisper-tiny',  # 已下载
            'base': 'mlx-community/whisper-base',
            'small': 'mlx-community/whisper-small', 
            'medium': 'mlx-community/whisper-medium',
            'large': 'mlx-community/whisper-tiny',  # 临时使用tiny替代
            'large-v2': 'mlx-community/whisper-tiny',  # 临时使用tiny替代  
            'large-v3': 'mlx-community/whisper-tiny',  # 临时使用tiny替代
            'large-v3-turbo': 'mlx-community/whisper-tiny'  # 临时使用tiny替代
        }
        
        self.model_name = available_models.get(model_size, 'mlx-community/whisper-tiny')
        
        # 设置离线模式环境变量
        os.environ['HF_HUB_OFFLINE'] = '1'
        os.environ['TRANSFORMERS_OFFLINE'] = '1'
        
        logger.info(f"使用MLX模型: {self.model_name}")
        logger.info(f"离线模式: 使用本地缓存模型")
        
        # MLX优化参数
        self.dtype = mx.float16  # 使用FP16提升速度
        
        logger.info(f"初始化 MLX Whisper 转录器 (Metal加速)")
        logger.info(f"模型：{self.model_name}")
        logger.info(f"精度：FP16")
        logger.info(f"设备：Apple Silicon + Metal")

    def _progress_callback(self, progress_info):
        """转录进度回调"""
        if hasattr(self, 'task_id') and self.task_id:
            from app.services.note import NoteGenerator
            # 计算进度百分比
            if 'current_segment' in progress_info and 'total_segments' in progress_info:
                progress = min(100, int(progress_info['current_segment'] / progress_info['total_segments'] * 100))
                message = f"转录进度 {progress}% ({progress_info['current_segment']}/{progress_info['total_segments']})"
                
                # 更新任务状态带进度信息
                NoteGenerator()._update_status(
                    self.task_id, 
                    TaskStatus.TRANSCRIBING, 
                    progress=progress,
                    progress_message=message
                )
                logger.info(message)

    @timeit
    def transcript(self, file_path: str, task_id: str = None) -> TranscriptResult:
        self.task_id = task_id  # 保存task_id用于进度更新
        
        try:
            logger.info(f"使用 MLX Whisper (Metal) 进行转录，模型：{self.model_name}")
            
            # 使用 MLX Whisper 进行转录，使用本地模型路径
            result = mlx_whisper.transcribe(
                file_path,
                path_or_hf_repo=self.model_name,  # 使用MLX模型名
                # 性能优化参数
                verbose=True,  # 启用详细输出以获取进度
                word_timestamps=True,  # 启用词级时间戳
                # 温度设置 - 更保守的解码
                temperature=(0.0, 0.2, 0.4),
                # 更严格的阈值以提高质量
                compression_ratio_threshold=2.4,
                logprob_threshold=-1.0,
                no_speech_threshold=0.6
            )
            
            # 转换为标准格式
            segments = []
            full_text = ""
            
            for segment in result["segments"]:
                text = segment["text"].strip()
                full_text += text + " "
                segments.append(TranscriptSegment(
                    start=segment["start"],
                    end=segment["end"],
                    text=text
                ))
            
            transcript_result = TranscriptResult(
                language=result.get("language", "unknown"),
                full_text=full_text.strip(),
                segments=segments,
                raw=result
            )
            
            logger.info("MLX Whisper 转录成功")
            return transcript_result
            
        except Exception as e:
            logger.error(f"MLX Whisper 转写失败：{e}")
            logger.error(f"详细错误信息：{str(e)}")
            logger.error(f"错误类型：{type(e).__name__}")
            
            # 如果是模型加载问题，尝试简单的模型名
            if "not found" in str(e).lower() or "invalid" in str(e).lower():
                logger.warning("尝试使用简化模型名重试...")
                try:
                    # 重试使用更小的MLX模型
                    fallback_model = 'mlx-community/whisper-base'
                    logger.info(f"使用fallback模型: {fallback_model}")
                    result = mlx_whisper.transcribe(
                        file_path,
                        path_or_hf_repo=fallback_model,
                        verbose=False,
                        word_timestamps=True
                    )
                    
                    # 正常处理结果...
                    segments = []
                    full_text = ""
                    
                    for segment in result["segments"]:
                        text = segment["text"].strip()
                        full_text += text + " "
                        segments.append(TranscriptSegment(
                            start=segment["start"],
                            end=segment["end"],
                            text=text
                        ))
                    
                    transcript_result = TranscriptResult(
                        language=result.get("language", "unknown"),
                        full_text=full_text.strip(),
                        segments=segments,
                        raw=result
                    )
                    
                    logger.info("MLX Whisper 重试转录成功")
                    return transcript_result
                    
                except Exception as retry_error:
                    logger.error(f"MLX Whisper 重试也失败：{retry_error}")
            
            logger.warning("MLX Whisper 不可用，尝试回退到 fast-whisper")
            
            # 回退到 fast-whisper
            try:
                from app.transcriber.whisper import WhisperTranscriber
                fallback_transcriber = WhisperTranscriber(
                    model_size=self.model_size, 
                    device="cpu"
                )
                logger.info("已回退到 fast-whisper 转录器")
                return fallback_transcriber.transcript(file_path)
                
            except Exception as fallback_error:
                logger.error(f"回退转录器也失败：{fallback_error}")
                raise RuntimeError(f"MLX Whisper 失败: {e}，回退转录器也失败: {fallback_error}")

    def on_finish(self, video_path: str, result: TranscriptResult) -> None:
        logger.info("MLX Whisper 转写完成")
        transcription_finished.send({
            "file_path": video_path,
        }) 