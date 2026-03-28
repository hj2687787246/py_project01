# 这个文件负责 RAG 问答生成链路，包括 Prompt 组装、检索结果拼接和模型调用。
from langchain_core.documents import Document

from langchain_community.chat_models import ChatTongyi
from langchain_community.embeddings import DashScopeEmbeddings
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.runnables import RunnableLambda, RunnablePassthrough, RunnableWithMessageHistory

from data import settings
from retrieval.history_store import get_history
from retrieval.vector_store import VectorStoreService


def print_prompt(prompt):
    # 这个调试函数的作用是把最终拼好的提示词打印出来，便于观察大模型到底收到了什么内容
    print("-" * 20)
    print(prompt.to_string())
    print("-" * 20)
    return prompt


class _OpenAIResponseMessage(object):
    def __init__(self, content):
        self.content = content


class _OpenAIResponseChoice(object):
    def __init__(self, content):
        self.message = _OpenAIResponseMessage(content)


class _OpenAIResponseDelta(object):
    def __init__(self, content):
        self.content = content


class _OpenAIResponseChunkChoice(object):
    def __init__(self, content):
        self.delta = _OpenAIResponseDelta(content)


class _OpenAIResponseChunk(object):
    def __init__(self, content):
        self.choices = [_OpenAIResponseChunkChoice(content)]


class _OpenAICompatResponse(object):
    def __init__(self, content):
        self.content = content
        self.choices = [_OpenAIResponseChoice(content)]

    def __iter__(self):
        for char in self.content:
            yield _OpenAIResponseChunk(char)


class _ChainCompatAdapter(object):
    def __init__(self, chain):
        self._chain = chain

    def invoke(self, value, config=None):
        content = self._chain.invoke(value, config)
        return _OpenAICompatResponse(content)


class RagService(object):
    def __init__(self):
        # 第 1 步：先准备向量检索服务，后面用户问题会先到这里查参考资料
        self.vector_store = VectorStoreService(DashScopeEmbeddings(model=settings.embedding_model_name))
        # 第 2 步：定义提示词模板，把“检索到的上下文 + 历史对话 + 当前问题”拼成最终提问内容
        self.prompt_template = ChatPromptTemplate.from_messages(
            [   ("system", "{persona}"),
                ("system", "以我提供的已知参考资料为主，简介和专业的回答用户问题，参考资料：{context}"),
                ("system", "并且我提供用户的对话历史记录如下："),
                MessagesPlaceholder("chat_history"),
                ("user", "请回答用户问题：{input}")
            ]
        )
        # 第 3 步：创建聊天模型对象，真正负责生成回答
        self.chat_model = ChatTongyi(model=settings.chat_model_name)
        # 第 4 步：把“检索 + 组装提示词 + 调模型 + 解析输出”串成完整链路
        self.chain = _ChainCompatAdapter(self.__get_chain())

    def __get_chain(self):
        # 创建一个链，把向量存储和模型连接起来
        retriever = self.vector_store.get_retriever()

        def format_document(docs: list[Document]):
            # 第 5 步：把检索器返回的文档列表整理成一段字符串，方便塞进提示词模板
            if not docs:
                return "无相关参考资料"

            formatted_str = ""
            for doc in docs:
                formatted_str += f"文档片段：{doc.page_content}\n文档来源：{doc.metadata}\n\n"

            return formatted_str

        def format_for_retriever(value: dict) -> str:
            # 第 6 步：从链路输入里只取出用户当前问题，交给 retriever 去检索
            return value["input"]

        def format_for_prompt_template(value):
            # 第 7 步：把并行步骤的输出重新整理成 prompt_template 需要的字段结构
            return {
                "input": value["input"]["input"],
                "context": value["context"],
                "chat_history": value["input"]["chat_history"],
                "persona": value["input"]["persona"]
            }

        chain = (
            # 第 8 步：并行准备两份数据
            # input 保留原始输入，context 则由“当前问题 -> 检索器 -> 文档格式化”得到
            {"input": RunnablePassthrough(),
             "context": RunnableLambda(format_for_retriever) | retriever | format_document}
            # 第 9 步：把整理后的数据送进提示词模板，再交给大模型生成答案，最后转成普通字符串
            | RunnableLambda(format_for_prompt_template) | self.prompt_template | print_prompt | self.chat_model | StrOutputParser()
        )
        # 第 10 步：给整条链加上“会话历史管理”，这样同一个 session_id 可以连续对话 #增强
        return RunnableWithMessageHistory(
            chain,
            get_history,
            input_messages_key="input",
            history_messages_key="chat_history"
        )
