from app.gpt.base import GPT
from app.gpt.prompt_builder import generate_base_prompt
from app.models.gpt_model import GPTSource
from app.gpt.prompt import BASE_PROMPT, AI_SUM, SCREENSHOT, LINK
from app.gpt.utils import fix_markdown
from app.models.transcriber_model import TranscriptSegment
from app.gpt.text_chunker import ChunkedSummarizer, TextChunker
from datetime import timedelta
from typing import List
from app.utils.logger import get_logger

logger = get_logger(__name__)


class UniversalGPT(GPT):
    def __init__(self, client, model: str, temperature: float = 0.7):
        self.client = client
        self.model = model
        self.temperature = temperature
        self.screenshot = False
        self.link = False
        
        # 初始化分块处理器，使用更保守的设置
        self.text_chunker = TextChunker(max_chars=25000, overlap_chars=1000)
        self.chunked_summarizer = ChunkedSummarizer(self, self.text_chunker)

    def _format_time(self, seconds: float) -> str:
        return str(timedelta(seconds=int(seconds)))[2:]

    def _build_segment_text(self, segments: List[TranscriptSegment]) -> str:
        return "\n".join(
            f"{self._format_time(seg.start)} - {seg.text.strip()}"
            for seg in segments
        )

    def ensure_segments_type(self, segments) -> List[TranscriptSegment]:
        return [TranscriptSegment(**seg) if isinstance(seg, dict) else seg for seg in segments]

    def create_messages(self, segments: List[TranscriptSegment], **kwargs):

        content_text = generate_base_prompt(
            title=kwargs.get('title'),
            segment_text=self._build_segment_text(segments),
            tags=kwargs.get('tags'),
            _format=kwargs.get('_format'),
            style=kwargs.get('style'),
            extras=kwargs.get('extras'),
        )

        # 检查文本内容长度，避免创建过大的请求
        if len(content_text) > 100000:  # 超过100k字符时记录警告
            logger.warning(f"内容文本过长: {len(content_text)} 字符")

        # ⛳ 组装 content 数组，支持 text + image_url 混合
        content = [{"type": "text", "text": content_text}]
        video_img_urls = kwargs.get('video_img_urls', [])

        # 限制图片数量，避免请求过大
        if video_img_urls and len(video_img_urls) > 10:
            logger.warning(f"图片数量过多({len(video_img_urls)})，只使用前10张")
            video_img_urls = video_img_urls[:10]

        for url in video_img_urls:
            content.append({
                "type": "image_url",
                "image_url": {
                    "url": url,
                    "detail": "auto"
                }
            })

        #  正确格式：整体包在一个 message 里，role + content array
        messages = [{
            "role": "user",
            "content": content
        }]

        return messages

    def list_models(self):
        try:
            return self.client.models.list()
        except Exception as e:
            # 如果 API 不支持 /models 端点（如 MiniMax），返回默认模型列表
            if "404" in str(e) or "not found" in str(e).lower():
                logger.warning(f"API 不支持 /models 端点，返回默认模型列表")
                return ["MiniMax-M2.5", "abab6.5s-chat", "abab6.5g-chat"]
            raise e

    def summarize(self, source: GPTSource) -> str:
        self.screenshot = source.screenshot
        self.link = source.link
        source.segment = self.ensure_segments_type(source.segment)

        # 检查文本长度，决定是否需要分块处理
        full_text = ""
        for segment in source.segment:
            full_text += segment.text + " "
        
        extras_text = source.extras or ""
        
        # 使用分块处理器判断是否需要分块
        if self.text_chunker.should_chunk(full_text, extras_text):
            logger.warning(f"文本过长 ({len(full_text)} 字符)，使用分块处理")
            return self.chunked_summarizer.summarize_in_chunks(source)
        
        # 文本长度适中，使用正常处理
        logger.info(f"文本长度适中 ({len(full_text)} 字符)，直接处理")
        
        try:
            messages = self.create_messages(
                source.segment,
                title=source.title,
                tags=source.tags,
                video_img_urls=source.video_img_urls,
                _format=source._format,
                style=source.style,
                extras=source.extras
            )
            response = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=0.7
            )
            content = response.choices[0].message.content.strip()
            # 清理 MiniMax 模型输出的思考标签
            import re
            content = re.sub(r'<think>.*?</think>', '', content, flags=re.DOTALL)
            content = re.sub(r'<reserved_.*?>', '', content, flags=re.DOTALL)
            return content.strip()
        except Exception as e:
            # 如果正常处理失败且是大小相关错误，回退到分块处理
            if "413" in str(e) or "too large" in str(e).lower() or "maximum context length" in str(e).lower():
                logger.warning(f"正常处理失败，回退到分块处理: {e}")
                return self.chunked_summarizer.summarize_in_chunks(source)
            else:
                raise e
