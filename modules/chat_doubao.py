"""
豆包（字节跳动）聊天模型封装模块
提供 LangChain 兼容的 ChatDoubao 类
"""

from typing import List, Optional, Any
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import BaseMessage, HumanMessage, AIMessage, SystemMessage
from langchain_core.outputs import ChatGeneration, ChatResult


class ChatDoubao(BaseChatModel):
    """豆包聊天模型封装（LangChain 兼容）"""

    volc_ak: Optional[str] = None
    volc_sk: Optional[str] = None
    volc_api_key: Optional[str] = None
    endpoint_id: str
    temperature: float = 0.7
    client: Any = None

    def __init__(
        self,
        endpoint_id: str,
        volc_ak: Optional[str] = None,
        volc_sk: Optional[str] = None,
        volc_api_key: Optional[str] = None,
        temperature: float = 0.7,
        **kwargs,
    ):
        super().__init__(
            volc_ak=volc_ak,
            volc_sk=volc_sk,
            volc_api_key=volc_api_key,
            endpoint_id=endpoint_id,
            temperature=temperature,
            **kwargs,
        )
        self._init_client()

    def _init_client(self):
        """初始化 Ark 客户端，优先使用方舟 API Key，回退到 AK/SK"""
        try:
            from volcenginesdkarkruntime import Ark
        except ImportError:
            try:
                from volcengine.ark import Ark  # 旧版命名
            except ImportError as e:
                raise ImportError(
                    f"豆包初始化失败：缺少依赖库。请运行：pip install 'volcengine-python-sdk[ark]'。错误：{e}"
                )

        if self.volc_api_key:
            self.client = Ark(api_key=self.volc_api_key)
        else:
            self.client = Ark(ak=self.volc_ak, sk=self.volc_sk)
    
    def _generate(
        self, 
        messages: List[BaseMessage], 
        stop: Optional[List[str]] = None, 
        run_manager: Optional[Any] = None, 
        **kwargs: Any
    ) -> ChatResult:
        """生成聊天响应"""
        volc_messages = []
        for msg in messages:
            if isinstance(msg, SystemMessage):
                volc_messages.append({"role": "system", "content": msg.content})
            elif isinstance(msg, HumanMessage):
                volc_messages.append({"role": "user", "content": msg.content})
            elif isinstance(msg, AIMessage):
                volc_messages.append({"role": "assistant", "content": msg.content})
            else:
                volc_messages.append({"role": "user", "content": str(msg.content)})
        
        response = self.client.chat.completions.create(
            model=self.endpoint_id,
            messages=volc_messages,
            temperature=self.temperature,
        )
        
        ai_message = AIMessage(content=response.choices[0].message.content)
        return ChatResult(generations=[ChatGeneration(message=ai_message)])
    
    @property
    def _llm_type(self) -> str:
        return "doubao"


DEFAULT_DOUBAO_MODEL = "doubao-1-5-pro-32k-250115"


def create_chat_doubao(api_key: str, temperature: float = 0.7) -> ChatDoubao:
    """
    创建豆包聊天模型实例

    支持的 API Key 写法（用英文冒号分隔）：
      1. 方舟 API Key 单段：`ark-xxxxx`（使用默认模型 doubao-1-5-pro-32k）
      2. 方舟 API Key + 模型/接入点：`ark-xxxxx:doubao-1-5-pro-32k-250115`
         或 `ark-xxxxx:ep-xxxxxxxx`
      3. 旧式 AK/SK + 接入点：`access_key:secret_key:ep-xxxxx`

    Args:
        api_key: 上述任一格式的字符串
        temperature: 温度参数

    Returns:
        ChatDoubao 实例

    Raises:
        ValueError: API Key 格式错误
    """
    # 兜底：去掉首尾空白 / 引号，统一中文冒号
    cleaned = api_key.strip().strip("'\"").replace("：", ":")
    parts = [p.strip() for p in cleaned.split(":") if p.strip()]

    if not parts:
        raise ValueError("豆包 API Key 不能为空")

    first = parts[0]

    # 方舟 API Key 路径（Bearer）
    if first.lower().startswith("ark-"):
        if len(parts) == 1:
            model_or_ep = DEFAULT_DOUBAO_MODEL
        else:
            model_or_ep = parts[1]
        return ChatDoubao(
            endpoint_id=model_or_ep,
            volc_api_key=first,
            temperature=temperature,
        )

    # 旧式 AK/SK 路径
    if len(parts) >= 3:
        return ChatDoubao(
            endpoint_id=parts[2],
            volc_ak=parts[0],
            volc_sk=parts[1],
            temperature=temperature,
        )

    raise ValueError(
        f"豆包 API Key 格式错误（收到 {len(parts)} 段，首段前缀={parts[0][:6] if parts else '空'!r}）。\n"
        "请使用以下任一格式：\n"
        "  - 方舟 API Key：ark-xxxxx（使用默认模型）\n"
        "  - 方舟 API Key + 模型：ark-xxxxx:doubao-1-5-pro-32k-250115\n"
        "  - 方舟 API Key + 接入点：ark-xxxxx:ep-xxxxxxxx\n"
        "  - 旧式 AK/SK：access_key:secret_key:ep-xxxxx"
    )
