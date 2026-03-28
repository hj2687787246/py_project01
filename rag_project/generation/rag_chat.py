from langchain_core.documents import Document

from langchain_community.chat_models import ChatTongyi
from langchain_community.embeddings import DashScopeEmbeddings
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.runnables import RunnableLambda, RunnablePassthrough, RunnableWithMessageHistory

from data import settings
from retrieval.history_store import get_history
from retrieval.vector_store import VectorStoreService


# 调试函数：打印最终发送给模型的 prompt，便于排查链路输入。
def print_prompt(prompt):
    print("-" * 20)
    print(prompt.to_string())
    print("-" * 20)
    return prompt


# 下面这一组对象把 LangChain 的字符串结果包装成兼容 OpenAI 风格的响应结构。
class _OpenAIResponseMessage(object):
    # 保存非流式响应里的 message.content。
    def __init__(self, content):
        self.content = content


class _OpenAIResponseChoice(object):
    # 构造与 OpenAI choices[*].message 兼容的对象。
    def __init__(self, content):
        self.message = _OpenAIResponseMessage(content)


class _OpenAIResponseDelta(object):
    # 保存流式响应里的 delta.content。
    def __init__(self, content):
        self.content = content


class _OpenAIResponseChunkChoice(object):
    # 构造与 OpenAI 流式 chunk 兼容的 choice 对象。
    def __init__(self, content):
        self.delta = _OpenAIResponseDelta(content)


class _OpenAIResponseChunk(object):
    # 把单个文本分片包装成 choices[*].delta.content 结构。
    def __init__(self, content):
        self.choices = [_OpenAIResponseChunkChoice(content)]


class _OpenAICompatResponse(object):
    # 把完整文本包装成兼容的非流式响应对象。
    def __init__(self, content):
        self.content = content
        self.choices = [_OpenAIResponseChoice(content)]

    # 兼容按字符迭代的场景，便于旧代码复用。
    def __iter__(self):
        for char in self.content:
            yield _OpenAIResponseChunk(char)


# 适配器：把 LangChain 的 invoke/stream 统一成页面当前可直接消费的响应格式。
class _ChainCompatAdapter(object):
    # 持有真实的 LangChain 链对象。
    def __init__(self, chain):
        self._chain = chain

    # 执行非流式调用，并把结果包装成兼容对象。
    def invoke(self, value, config=None):
        content = self._chain.invoke(value, config)
        return _OpenAICompatResponse(content)

    # 执行流式调用，并把每个分片包装成兼容对象。
    def stream(self, value, config=None):
        for chunk in self._chain.stream(value, config):
            # 把分片包装成兼容对象。
            yield _OpenAIResponseChunk(chunk)


# RAG 服务：负责组装检索、Prompt、模型和会话记忆。
class RagService(object):
    # 初始化向量检索、Prompt 模板、聊天模型和最终链路。
    def __init__(self):
        self.vector_store = VectorStoreService(DashScopeEmbeddings(model=settings.embedding_model_name))
        self.prompt_template = ChatPromptTemplate.from_messages(
            [
                ("system", "{persona}"),
                ("system", "以我提供的已知参考资料为主，简洁和专业地回答用户问题，参考资料：{context}"),
                ("system", "并且我提供用户的对话历史记录如下："),
                MessagesPlaceholder("chat_history"),
                ("user", "请回答用户问题：{input}"),
            ]
        )
        self.chat_model = ChatTongyi(model=settings.chat_model_name)
        self.chain = _ChainCompatAdapter(self.__get_chain())

    # 构建完整链路：检索上下文，拼装 Prompt，调用模型，再挂上会话历史。
    def __get_chain(self):
        # 先拿到向量检索器，后续根据用户问题召回上下文。
        retriever = self.vector_store.get_retriever()

        # 把召回文档整理成纯文本，交给 prompt 模板使用。
        def format_document(docs: list[Document]):
            if not docs:
                return "无相关参考资料"

            formatted_str = ""
            for doc in docs:
                formatted_str += f"文档片段：{doc.page_content}\n文档来源：{doc.metadata}\n\n"

            return formatted_str

        # Retriever 只需要当前用户问题，不需要整包链路输入。
        def format_for_retriever(value: dict) -> str:
            return value["input"]

        # 把并行步骤的输出整理成 prompt 模板需要的字段结构。
        def format_for_prompt_template(value):
            return {
                "input": value["input"]["input"],
                "context": value["context"],
                "chat_history": value["input"]["chat_history"],
                "persona": value["input"]["persona"],
            }

        # 主链路先并行准备原始输入和检索上下文，再交给 Prompt 和模型生成答案。
        chain = (
            {
                "input": RunnablePassthrough(),
                "context": RunnableLambda(format_for_retriever) | retriever | format_document,
            }
            | RunnableLambda(format_for_prompt_template)
            | self.prompt_template
            | print_prompt
            | self.chat_model
            | StrOutputParser()
        )

        # 给主链路挂上会话历史，让同一 session_id 能连续对话。
        return RunnableWithMessageHistory(
            chain,
            get_history,
            input_messages_key="input",
            history_messages_key="chat_history",
        )
