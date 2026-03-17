import os
import json
import tempfile
import concurrent.futures
from pathlib import Path
from typing import List, Tuple, Optional
import subprocess
import logging

from app.decorators.timeit import timeit
from app.models.transcriber_model import TranscriptSegment, TranscriptResult
from app.transcriber.base import Transcriber
from app.utils.logger import get_logger
# 暂时注释掉 FFmpeg 检查以避免导入错误
# from ffmpeg_helper import ensure_ffmpeg_or_raise

logger = get_logger(__name__)

class ParallelTranscriber(Transcriber):
    """
    并行分段转写器
    将长音频分割成多个片段，并行转写后合并结果
    """
    
    def __init__(
        self,
        base_transcriber_type: str = "mlx-whisper",
        segment_length: int = 300,  # 每段时长（秒），默认5分钟
        max_workers: Optional[int] = None,  # 最大并行数，默认为CPU核心数
        overlap_seconds: float = 2.0,  # 段间重叠时间，避免断词
        model_size: str = "base",
        device: str = "cuda"
    ):
        """
        初始化并行转写器
        
        Args:
            base_transcriber_type: 基础转写器类型
            segment_length: 每个音频段的长度（秒）
            max_workers: 最大并行工作线程数
            overlap_seconds: 段间重叠时间
            model_size: 模型大小
            device: 设备类型
        """
        self.base_transcriber_type = base_transcriber_type
        self.segment_length = segment_length
        self.overlap_seconds = overlap_seconds
        self.model_size = model_size
        self.device = device
        
        # 确保FFmpeg可用 (暂时注释以避免错误)
        # ensure_ffmpeg_or_raise()
        
        # 设置并行工作数量
        if max_workers is None:
            # 根据转写器类型和设备自动确定
            if base_transcriber_type == "groq":
                max_workers = 3  # Groq API有速率限制
            elif device == "cuda":
                max_workers = min(4, os.cpu_count() or 1)  # GPU内存限制
            else:
                max_workers = os.cpu_count() or 1
                
        self.max_workers = max_workers
        logger.info(f"初始化并行转写器: {base_transcriber_type}, 段长度: {segment_length}s, 并发数: {max_workers}")

    def _get_audio_duration(self, audio_file: str) -> float:
        """获取音频文件时长"""
        try:
            result = subprocess.run([
                'ffprobe', '-v', 'quiet', '-show_entries', 'format=duration',
                '-of', 'csv=p=0', audio_file
            ], capture_output=True, text=True, check=True)
            return float(result.stdout.strip())
        except (subprocess.CalledProcessError, ValueError) as e:
            logger.error(f"获取音频时长失败: {e}")
            raise

    def _split_audio(self, audio_file: str, temp_dir: str) -> List[Tuple[str, float, float]]:
        """
        分割音频文件
        
        Returns:
            List[Tuple[文件路径, 开始时间, 结束时间]]
        """
        duration = self._get_audio_duration(audio_file)
        logger.info(f"音频总时长: {duration:.1f}s, 将分割为 {self.segment_length}s 的片段")
        
        segments = []
        start_time = 0.0
        segment_index = 0
        
        while start_time < duration:
            end_time = min(start_time + self.segment_length + self.overlap_seconds, duration)
            
            # 生成分段文件路径
            segment_file = os.path.join(temp_dir, f"segment_{segment_index:03d}.wav")
            
            # 使用FFmpeg提取音频段
            cmd = [
                'ffmpeg', '-i', audio_file, '-ss', str(start_time),
                '-t', str(end_time - start_time), '-ar', '16000',
                '-ac', '1', '-y', segment_file
            ]
            
            try:
                subprocess.run(cmd, check=True, capture_output=True)
                segments.append((segment_file, start_time, min(start_time + self.segment_length, duration)))
                logger.debug(f"创建音频段 {segment_index}: {start_time:.1f}s - {end_time:.1f}s")
            except subprocess.CalledProcessError as e:
                logger.error(f"分割音频段失败: {e}")
                raise
                
            start_time += self.segment_length
            segment_index += 1
            
        logger.info(f"音频分割完成，共 {len(segments)} 个片段")
        return segments

    def _create_base_transcriber(self):
        """创建基础转写器实例，避免循环导入"""
        # 延迟导入避免循环依赖
        if self.base_transcriber_type == "fast-whisper":
            from app.transcriber.whisper import WhisperTranscriber
            return WhisperTranscriber(model_size=self.model_size, device=self.device)
        elif self.base_transcriber_type == "groq":
            from app.transcriber.groq import GroqTranscriber
            return GroqTranscriber()
        elif self.base_transcriber_type == "mlx-whisper":
            from app.transcriber.mlx_whisper_transcriber import MLXWhisperTranscriber
            return MLXWhisperTranscriber(model_size=self.model_size)
        elif self.base_transcriber_type == "bcut":
            from app.transcriber.bcut import BcutTranscriber
            return BcutTranscriber()
        elif self.base_transcriber_type == "kuaishou":
            from app.transcriber.kuaishou import KuaishouTranscriber
            return KuaishouTranscriber()
        else:
            # 默认使用 fast-whisper
            from app.transcriber.whisper import WhisperTranscriber
            return WhisperTranscriber(model_size=self.model_size, device=self.device)

    def _transcribe_segment(self, segment_info: Tuple[str, float, float]) -> Tuple[float, float, TranscriptResult]:
        """
        转写单个音频段
        
        Args:
            segment_info: (文件路径, 开始时间, 结束时间)
            
        Returns:
            (开始时间, 结束时间, 转写结果)
        """
        segment_file, start_time, end_time = segment_info
        
        try:
            # 为每个工作线程创建独立的转写器实例
            transcriber = self._create_base_transcriber()
            
            logger.debug(f"开始转写片段: {start_time:.1f}s - {end_time:.1f}s")
            result = transcriber.transcript(segment_file)
            
            # 调整时间戳
            adjusted_segments = []
            for segment in result.segments:
                adjusted_segments.append(TranscriptSegment(
                    start=segment.start + start_time,
                    end=segment.end + start_time,
                    text=segment.text
                ))
            
            adjusted_result = TranscriptResult(
                language=result.language,
                full_text=result.full_text,
                segments=adjusted_segments,
                raw=result.raw
            )
            
            logger.debug(f"片段转写完成: {start_time:.1f}s - {end_time:.1f}s")
            return start_time, end_time, adjusted_result
            
        except Exception as e:
            logger.error(f"转写片段失败 {start_time:.1f}s - {end_time:.1f}s: {e}")
            raise
        finally:
            # 清理临时文件
            try:
                os.remove(segment_file)
            except OSError:
                pass

    def _merge_results(self, segment_results: List[Tuple[float, float, TranscriptResult]]) -> TranscriptResult:
        """
        合并多个片段的转写结果
        
        Args:
            segment_results: 按开始时间排序的片段结果列表
            
        Returns:
            合并后的转写结果
        """
        if not segment_results:
            raise ValueError("没有转写结果可合并")
            
        # 按开始时间排序
        segment_results.sort(key=lambda x: x[0])
        
        merged_segments = []
        merged_text = ""
        primary_language = segment_results[0][2].language
        
        for start_time, end_time, result in segment_results:
            # 处理重叠部分
            if merged_segments and self.overlap_seconds > 0:
                # 移除重叠部分的重复内容
                overlap_start = start_time
                overlap_end = start_time + self.overlap_seconds
                
                # 过滤掉重叠时间段的segments
                filtered_segments = [
                    seg for seg in result.segments 
                    if seg.start >= overlap_end or len(merged_segments) == 0
                ]
            else:
                filtered_segments = result.segments
                
            merged_segments.extend(filtered_segments)
            
            # 合并文本（去重叠）
            if filtered_segments:
                segment_text = " ".join(seg.text for seg in filtered_segments)
                if merged_text and not merged_text.endswith(" "):
                    merged_text += " "
                merged_text += segment_text
                
        logger.info(f"合并完成，共 {len(merged_segments)} 个片段，总文本长度: {len(merged_text)}")
        
        return TranscriptResult(
            language=primary_language,
            full_text=merged_text.strip(),
            segments=merged_segments,
            raw={"method": "parallel_transcription", "segments_count": len(segment_results)}
        )

    @timeit
    def transcript(self, file_path: str, task_id: str = None) -> TranscriptResult:
        """
        并行转写音频文件
        
        Args:
            file_path: 音频文件路径
            
        Returns:
            转写结果
        """
        logger.info(f"开始并行转写: {file_path}")
        
        # 检查音频时长，如果太短就直接用单线程转写
        duration = self._get_audio_duration(file_path)
        if duration < self.segment_length * 1.5:
            logger.info(f"音频时长 {duration:.1f}s 较短，使用单线程转写")
            transcriber = self._create_base_transcriber()
            return transcriber.transcript(file_path)
        
        with tempfile.TemporaryDirectory() as temp_dir:
            try:
                # 1. 分割音频
                segments = self._split_audio(file_path, temp_dir)
                
                # 2. 并行转写
                segment_results = []
                failed_segments = []
                
                with concurrent.futures.ThreadPoolExecutor(max_workers=self.max_workers) as executor:
                    # 提交所有任务
                    future_to_segment = {
                        executor.submit(self._transcribe_segment, segment_info): segment_info
                        for segment_info in segments
                    }
                    
                    # 收集结果
                    for future in concurrent.futures.as_completed(future_to_segment):
                        segment_info = future_to_segment[future]
                        try:
                            result = future.result()
                            segment_results.append(result)
                            logger.debug(f"片段 {segment_info[1]:.1f}s-{segment_info[2]:.1f}s 转写成功")
                        except Exception as e:
                            logger.error(f"片段 {segment_info[1]:.1f}s-{segment_info[2]:.1f}s 转写失败: {e}")
                            failed_segments.append(segment_info)
                
                if failed_segments:
                    logger.warning(f"有 {len(failed_segments)} 个片段转写失败")
                    
                if not segment_results:
                    raise Exception("所有音频片段转写都失败了")
                
                # 3. 合并结果
                final_result = self._merge_results(segment_results)
                
                logger.info(f"并行转写完成，成功: {len(segment_results)}/{len(segments)} 片段")
                return final_result
                
            except Exception as e:
                logger.error(f"并行转写失败: {e}")
                # 降级到单线程转写
                logger.info("降级到单线程转写...")
                transcriber = self._create_base_transcriber()
                return transcriber.transcript(file_path)