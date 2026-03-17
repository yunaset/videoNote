from typing import Optional, Union

from openai import OpenAI

from app.utils.logger import get_logger

logging= get_logger(__name__)
class OpenAICompatibleProvider:
    def __init__(self, api_key: str, base_url: str, model: Union[str, None]=None):
        self.client = OpenAI(api_key=api_key, base_url=base_url)
        self.model = model

    @property
    def get_client(self):
        return self.client

    @staticmethod
    def test_connection(api_key: str, base_url: str) -> bool:
        try:
            client = OpenAI(api_key=api_key, base_url=base_url)
            # 尝试调用 /models 端点，如果失败则尝试聊天端点
            try:
                model = client.models.list()
                logging.info("连通性测试成功")
                return True
            except Exception as model_err:
                # 如果 /models 端点不支持（如 MiniMax），尝试发送一个简单的聊天请求
                if "404" in str(model_err) or "not found" in str(model_err).lower():
                    # 尝试使用 MiniMax 支持的模型进行测试
                    test_models = ["MiniMax-M2.5", "abab6.5s-chat", "gpt-3.5-turbo"]
                    for test_model in test_models:
                        try:
                            client.chat.completions.create(
                                model=test_model,
                                messages=[{"role": "user", "content": "hi"}],
                                max_tokens=1
                            )
                            logging.info(f"连通性测试成功 (模型: {test_model})")
                            return True
                        except Exception as model_err_inner:
                            # 如果是模型不支持错误，尝试下一个模型
                            if "unknown model" in str(model_err_inner).lower() or "invalid model" in str(model_err_inner).lower():
                                continue
                            # 如果是认证错误，说明 API key 可能无效，但连接是通的
                            if "401" in str(model_err_inner) or "authentication" in str(model_err_inner).lower():
                                logging.info("连通性测试成功（API需要有效密钥）")
                                return True
                            # 其他错误
                            logging.info(f"连通性测试失败：{model_err_inner}")
                            return False
                    logging.info("连通性测试失败：所有测试模型都不支持")
                    return False
                logging.info(f"连通性测试失败：{model_err}")
                return False
        except Exception as e:
            logging.info(f"连通性测试失败：{e}")
            return False