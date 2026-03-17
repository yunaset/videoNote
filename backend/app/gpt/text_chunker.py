import math
import re
from typing import List, Dict, Any
from app.models.transcriber_model import TranscriptSegment
from app.utils.logger import get_logger

logger = get_logger(__name__)


def clean_think_tags(content: str) -> str:
    """清理模型输出的思考标签"""
    content = re.sub(r'<think>.*?</think>', '', content, flags=re.DOTALL)
    content = re.sub(r'<reserved_.*?>', '', content, flags=re.DOTALL)
    return content.strip()

class TextChunker:
    """
    文本分块器，用于将长文本分割成适合API处理的块
    """
    
    def __init__(self, max_chars: int = 30000, overlap_chars: int = 1000):
        """
        初始化文本分块器
        
        Args:
            max_chars: 每块最大字符数
            overlap_chars: 块间重叠字符数，用于保持上下文连贯性
        """
        self.max_chars = max_chars
        self.overlap_chars = overlap_chars
        
    def estimate_request_size(self, text: str, extras: str = "") -> int:
        """估算请求大小（字符数）"""
        # 包括提示词、标题、标签等的大概大小，更保守的估算
        base_size = 5000  # 提示词等基础内容，增加到5000
        return base_size + len(text) + len(extras)
    
    def should_chunk(self, text: str, extras: str = "") -> bool:
        """判断是否需要分块"""
        estimated_size = self.estimate_request_size(text, extras)
        return estimated_size > self.max_chars
    
    def chunk_by_segments(self, segments: List[TranscriptSegment], max_chars: int = None) -> List[List[TranscriptSegment]]:
        """
        根据时间段分割文本，保持语义完整性
        
        Args:
            segments: 转写片段列表
            max_chars: 每块最大字符数，如果为None则使用实例默认值
            
        Returns:
            分割后的片段组列表
        """
        if max_chars is None:
            max_chars = self.max_chars
            
        if not segments:
            return []
        
        chunks = []
        current_chunk = []
        current_chars = 0
        
        for segment in segments:
            segment_chars = len(segment.text)
            
            # 如果加入当前段落会超出限制，且当前块不为空，则创建新块
            if current_chars + segment_chars > max_chars and current_chunk:
                chunks.append(current_chunk)
                
                # 添加重叠部分以保持上下文
                overlap_chars = 0
                overlap_segments = []
                for prev_segment in reversed(current_chunk):
                    if overlap_chars + len(prev_segment.text) <= self.overlap_chars:
                        overlap_segments.insert(0, prev_segment)
                        overlap_chars += len(prev_segment.text)
                    else:
                        break
                
                current_chunk = overlap_segments
                current_chars = overlap_chars
            
            current_chunk.append(segment)
            current_chars += segment_chars
        
        # 添加最后一块
        if current_chunk:
            chunks.append(current_chunk)
        
        logger.info(f"文本分块完成：总段落 {len(segments)} -> {len(chunks)} 个块")
        return chunks
    
    def chunk_by_text(self, text: str, max_chars: int = None) -> List[str]:
        """
        简单的文本分块（按字符数）
        
        Args:
            text: 要分割的文本
            max_chars: 每块最大字符数
            
        Returns:
            分割后的文本块列表
        """
        if max_chars is None:
            max_chars = self.max_chars
            
        if len(text) <= max_chars:
            return [text]
        
        chunks = []
        start = 0
        text_len = len(text)
        
        while start < text_len:
            end = start + max_chars
            
            if end >= text_len:
                # 最后一块
                chunks.append(text[start:])
                break
            
            # 尝试在句号、问号、感叹号处分割
            chunk_text = text[start:end]
            
            # 寻找最后一个句子结束符
            last_sentence_end = max(
                chunk_text.rfind('。'),
                chunk_text.rfind('？'),
                chunk_text.rfind('！'),
                chunk_text.rfind('.'),
                chunk_text.rfind('?'),
                chunk_text.rfind('!')
            )
            
            if last_sentence_end > len(chunk_text) * 0.7:  # 如果句子结束符在后70%位置
                end = start + last_sentence_end + 1
            else:
                # 寻找最后一个空格或换行符
                last_space = max(chunk_text.rfind(' '), chunk_text.rfind('\n'))
                if last_space > len(chunk_text) * 0.8:  # 如果空格在后80%位置
                    end = start + last_space
            
            chunks.append(text[start:end])
            
            # 添加重叠
            start = max(start + 1, end - self.overlap_chars)
        
        logger.info(f"文本分块完成：{len(text)} 字符 -> {len(chunks)} 个块")
        return chunks

class ChunkedSummarizer:
    """
    分块总结器，处理过长的文本内容
    """
    
    def __init__(self, gpt_client, chunker: TextChunker = None):
        """
        初始化分块总结器
        
        Args:
            gpt_client: GPT客户端实例
            chunker: 文本分块器，如果为None则创建默认的
        """
        self.gpt = gpt_client
        self.chunker = chunker or TextChunker()
        
    def summarize_in_chunks(self, source) -> str:
        """
        分块总结长文本
        
        Args:
            source: GPTSource对象
            
        Returns:
            合并后的总结文本
        """
        # 检查是否需要分块
        full_text = ""
        for segment in source.segment:
            full_text += segment.text + " "
            
        extras_text = source.extras or ""
        
        if not self.chunker.should_chunk(full_text, extras_text):
            # 不需要分块，直接处理
            logger.info("文本长度适中，直接总结")
            return self.gpt.summarize(source)
        
        logger.info(f"文本过长 ({len(full_text)} 字符)，开始分块处理")
        
        # 分块处理
        segment_chunks = self.chunker.chunk_by_segments(source.segment)
        summaries = []
        
        for i, chunk_segments in enumerate(segment_chunks):
            logger.info(f"处理第 {i+1}/{len(segment_chunks)} 块 ({len(chunk_segments)} 个片段)")
            
            # 创建当前块的source对象
            chunk_source = type(source)(
                title=source.title,
                description=source.description,
                segment=chunk_segments,
                tags=source.tags,
                screenshot=source.screenshot,
                video_img_urls=source.video_img_urls,
                link=source.link,
                _format=source._format,
                style=source.style,
                extras=f"这是第{i+1}部分，共{len(segment_chunks)}部分。" + (source.extras or "")
            )
            
            try:
                # 直接调用API，避免递归调用summarize方法
                messages = self.gpt.create_messages(
                    chunk_source.segment,
                    title=chunk_source.title,
                    tags=chunk_source.tags,
                    video_img_urls=chunk_source.video_img_urls,
                    _format=chunk_source._format,
                    style=chunk_source.style,
                    extras=chunk_source.extras
                )
                response = self.gpt.client.chat.completions.create(
                    model=self.gpt.model,
                    messages=messages,
                    temperature=0.7
                )
                chunk_summary = clean_think_tags(response.choices[0].message.content.strip())
                summaries.append(f"## 第{i+1}部分\n\n{chunk_summary}")
                logger.info(f"第 {i+1} 块处理完成")
            except Exception as e:
                logger.error(f"第 {i+1} 块处理失败: {e}")
                # 降级处理：如果单块仍然过大，尝试进一步分割
                if "413" in str(e) or "too large" in str(e).lower():
                    logger.warning(f"第 {i+1} 块仍然过大，尝试进一步分割")
                    sub_summaries = self._handle_oversized_chunk(chunk_source, i+1)
                    summaries.extend(sub_summaries)
                else:
                    summaries.append(f"## 第{i+1}部分\n\n[处理失败: {str(e)}]")
        
        # 合并所有总结
        if len(summaries) == 1:
            return summaries[0]
        else:
            # 如果有多个部分，可以选择是否进行二次总结
            combined_summary = self._combine_summaries(summaries, source)
            return combined_summary
    
    def _handle_oversized_chunk(self, chunk_source, chunk_index: int) -> List[str]:
        """处理过大的块"""
        # 进一步细分
        text = " ".join(seg.text for seg in chunk_source.segment)
        text_chunks = self.chunker.chunk_by_text(text, max_chars=20000)  # 更小的块
        
        sub_summaries = []
        for j, text_chunk in enumerate(text_chunks):
            try:
                # 创建简化的提示词
                simple_prompt = f"请总结以下内容：\n\n{text_chunk}"
                
                # 直接调用底层API
                messages = [{"role": "user", "content": simple_prompt}]
                response = self.gpt.client.chat.completions.create(
                    model=self.gpt.model,
                    messages=messages,
                    temperature=0.7
                )
                
                summary = clean_think_tags(response.choices[0].message.content.strip())
                sub_summaries.append(f"## 第{chunk_index}.{j+1}部分\n\n{summary}")
                logger.info(f"第 {chunk_index}.{j+1} 子块处理完成")
                
            except Exception as e:
                logger.error(f"第 {chunk_index}.{j+1} 子块处理失败: {e}")
                sub_summaries.append(f"## 第{chunk_index}.{j+1}部分\n\n[处理失败: {str(e)}]")
        
        return sub_summaries
    
    def _combine_summaries(self, summaries: List[str], source) -> str:
        """合并多个总结"""
        combined_text = "\n\n".join(summaries)
        
        # 如果合并后的总结仍然很长，可能需要进一步总结
        if len(combined_text) > 30000:  # 如果合并后超过30k字符
            logger.info("合并的总结过长，进行二次总结")
            try:
                # 创建二次总结的提示
                secondary_prompt = f"""请将以下分段总结合并为一个完整的笔记：

{combined_text}

要求：
1. 保持各部分的核心要点
2. 去除重复内容
3. 确保逻辑连贯
4. 使用{source.style}风格
"""
                
                messages = [{"role": "user", "content": secondary_prompt}]
                response = self.gpt.client.chat.completions.create(
                    model=self.gpt.model,
                    messages=messages,
                    temperature=0.5
                )
                
                return clean_think_tags(response.choices[0].message.content.strip())

            except Exception as e:
                logger.error(f"二次总结失败: {e}")
                return combined_text  # 返回原始合并结果
        
        return combined_text