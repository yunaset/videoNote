"""
GPT服务提供者实现
"""
import logging
from typing import Optional, Dict, Any

from app.core.interfaces import GPTProvider
from app.gpt.gpt_factory import GPTFactory
from app.services.provider import ProviderService
from app.models.model_config import ModelConfig
from app.models.gpt_model import GPTSource
from app.exceptions.provider import ProviderError
from app.enmus.exception import ProviderErrorEnum

logger = logging.getLogger(__name__)


class UniversalGPTProvider(GPTProvider):
    """通用GPT服务提供者"""
    
    def __init__(self, provider_id: str = None, model_name: str = None):
        self.provider_id = provider_id
        self.model_name = model_name
        self.logger = logger
        self._gpt_instance = None
    
    @property
    def name(self) -> str:
        return f"GPT-{self.provider_id or 'default'}"
    
    def is_available(self) -> bool:
        """检查GPT服务是否可用"""
        try:
            if self.provider_id:
                provider = ProviderService.get_provider_by_id(self.provider_id)
                return provider is not None
            return True
        except Exception as e:
            self.logger.error(f"检查GPT服务可用性失败: {e}")
            return False
    
    def _get_gpt_instance(self):
        """获取GPT实例（懒加载）"""
        if self._gpt_instance is not None:
            return self._gpt_instance
        
        if not self.provider_id:
            raise ProviderError(
                code=ProviderErrorEnum.NOT_FOUND.code,
                message="未指定GPT提供者ID"
            )
        
        provider = ProviderService.get_provider_by_id(self.provider_id)
        if not provider:
            raise ProviderError(
                code=ProviderErrorEnum.NOT_FOUND.code,
                message=f"未找到GPT提供者: {self.provider_id}"
            )
        
        config = ModelConfig(
            api_key=provider["api_key"],
            base_url=provider["base_url"],
            model_name=self.model_name or provider.get("default_model", "gpt-3.5-turbo"),
            provider=provider["type"],
            name=provider["name"],
        )
        
        self._gpt_instance = GPTFactory.from_config(config)
        self.logger.info(f"创建GPT实例: {self.name}")
        return self._gpt_instance
    
    def generate_note(
        self,
        transcript: str,
        prompt_template: str,
        **kwargs
    ) -> str:
        """基于转录文本生成笔记"""
        try:
            gpt = self._get_gpt_instance()
            
            # 构建GPTSource对象
            source = GPTSource(
                title=kwargs.get('title', '未知标题'),
                segment=kwargs.get('segments', []),
                tags=kwargs.get('tags', []),
                screenshot=kwargs.get('screenshot', False),
                video_img_urls=kwargs.get('video_img_urls', []),
                link=kwargs.get('link', False),
                _format=kwargs.get('format', []),
                style=kwargs.get('style'),
                extras=kwargs.get('extras'),
            )
            
            # 调用GPT生成
            note_content = gpt.summarize(source)
            
            if not note_content:
                raise Exception("GPT返回空内容")
            
            self.logger.info(f"GPT生成完成: {len(note_content)} 字符")
            return note_content
            
        except Exception as e:
            error_msg = f"GPT生成笔记失败: {str(e)}"
            self.logger.error(error_msg)
            raise Exception(error_msg)


class CachedGPTProvider(UniversalGPTProvider):
    """带缓存的GPT服务提供者"""
    
    def __init__(self, provider_id: str = None, model_name: str = None, cache_provider=None):
        super().__init__(provider_id, model_name)
        self.cache_provider = cache_provider
        self.cache_ttl = 3600  # 1小时缓存
    
    def _generate_cache_key(self, transcript: str, prompt_template: str, **kwargs) -> str:
        """生成缓存键"""
        import hashlib
        
        # 构建用于缓存的字符串
        cache_string = f"{transcript[:100]}|{prompt_template}|{kwargs.get('style', '')}|{kwargs.get('format', [])}"
        
        # 生成MD5哈希
        return f"gpt:note:{hashlib.md5(cache_string.encode()).hexdigest()}"
    
    def generate_note(
        self,
        transcript: str,
        prompt_template: str,
        **kwargs
    ) -> str:
        """生成笔记（带缓存）"""
        # 如果没有缓存提供者，直接调用父类方法
        if not self.cache_provider:
            return super().generate_note(transcript, prompt_template, **kwargs)
        
        # 生成缓存键
        cache_key = self._generate_cache_key(transcript, prompt_template, **kwargs)
        
        # 尝试从缓存获取
        try:
            cached_content = self.cache_provider.get(cache_key)
            if cached_content:
                self.logger.info("使用GPT缓存结果")
                return cached_content
        except Exception as e:
            self.logger.warning(f"获取GPT缓存失败: {e}")
        
        # 缓存未命中，生成新内容
        content = super().generate_note(transcript, prompt_template, **kwargs)
        
        # 保存到缓存
        try:
            self.cache_provider.set(cache_key, content, ttl=self.cache_ttl)
            self.logger.debug("GPT结果已缓存")
        except Exception as e:
            self.logger.warning(f"保存GPT缓存失败: {e}")
        
        return content


class GPTProviderFactory:
    """GPT提供者工厂"""
    
    @staticmethod
    def create_provider(
        provider_id: str,
        model_name: str = None,
        use_cache: bool = True,
        cache_provider=None
    ) -> GPTProvider:
        """创建GPT提供者实例"""
        if use_cache and cache_provider:
            return CachedGPTProvider(provider_id, model_name, cache_provider)
        else:
            return UniversalGPTProvider(provider_id, model_name)
    
    @staticmethod
    def create_default_provider(config=None) -> GPTProvider:
        """创建默认GPT提供者"""
        from app.core.config import get_settings
        config = config or get_settings()
        
        # 使用第一个可用的提供者
        try:
            providers = ProviderService.get_all_providers()
            if providers:
                first_provider = providers[0]
                return GPTProviderFactory.create_provider(
                    provider_id=first_provider["id"],
                    model_name=config.default_gpt_model
                )
        except Exception as e:
            logger.error(f"获取默认GPT提供者失败: {e}")
        
        # 如果没有配置的提供者，返回基础实现
        return UniversalGPTProvider()


def create_gpt_provider(
    provider_id: str = None,
    model_name: str = None,
    use_cache: bool = True,
    cache_provider=None
) -> GPTProvider:
    """便捷函数：创建GPT提供者"""
    if provider_id:
        return GPTProviderFactory.create_provider(
            provider_id, model_name, use_cache, cache_provider
        )
    else:
        return GPTProviderFactory.create_default_provider()