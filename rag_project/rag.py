from xml.dom.minidom import Document

from langchain_community.chat_models import ChatTongyi
from langchain_community.embeddings import DashScopeEmbeddings
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.runnables import RunnablePassthrough, RunnableWithMessageHistory, RunnableLambda

from rag_project.file_history_store import get_history
from rag_project.vector_stores import VectorStoreService
import config_data as config
def print_prompt(prompt):
    # 这个调试函数的作用是把最终拼好的提示词打印出来，便于观察大模型到底收到了什么内容
    print("-" * 20)
    print(prompt.to_string())
    print("-" * 20)
    return prompt

class RagService(object):
    def __init__(self):
        # 第 1 步：先准备向量检索服务，后面用户问题会先到这里查参考资料
        self.vector_store = VectorStoreService(DashScopeEmbeddings(model=config.embedding_model_name))
        # 第 2 步：定义提示词模板，把“检索到的上下文 + 历史对话 + 当前问题”拼成最终提问内容
        self.prompt_template = ChatPromptTemplate.from_messages(
            [
                ("system", "以我提供的已知参考资料为主，简介和专业的回答用户问题，参考资料：{context}"),
                ("system", "并且我提供用户的对话历史记录如下："),
                MessagesPlaceholder("chat_history"),
                ("user", "请回答用户问题：{input}")
            ]
        )
        # 第 3 步：创建聊天模型对象，真正负责生成回答
        self.chat_model = ChatTongyi(model=config.chat_model_name)
        # 第 4 步：把“检索 + 组装提示词 + 调模型 + 解析输出”串成完整链路
        self.chain = self.__get_chain()

    # 定义链路
    def __get_chain(self):
        # 创建一个链，把向量存储和模型连接起来
        retriever = self.vector_store.get_retriever()

        # 定义文档格式化函数
        def format_document(docs: list[Document]):
            # 第 5 步：把检索器返回的文档列表整理成一段字符串，方便塞进提示词模板
            if not docs:
                return "无相关参考资料"

            formatted_str = ""
            for doc in docs:
                formatted_str += f"文档片段：{doc.page_content}\n文档来源：{doc.metadata}\n\n"

            return formatted_str

        # 定义输入格式化函数
        def format_for_retriever(value: dict) -> str:
            # 第 6 步：从链路输入里只取出用户当前问题，交给 retriever 去检索
            return value["input"]

        # 定义输出格式化函数
        def format_for_prompt_template(value):
            # 第 7 步：把并行步骤的输出重新整理成 prompt_template 需要的字段结构
            new_value = {
                "input": value["input"]["input"],
                "context": value["context"],
                "chat_history": value["input"]["chat_history"]
            }
            return new_value

        chain = (
            # 第 8 步：并行准备两份数据
            # input 保留原始输入，context 则由“当前问题 -> 检索器 -> 文档格式化”得到
            {"input": RunnablePassthrough(),
             "context": RunnableLambda(format_for_retriever) | retriever | format_document}
            # 第 9 步：把整理后的数据送进提示词模板，再交给大模型生成答案，最后转成普通字符串
            | RunnableLambda(format_for_prompt_template) | self.prompt_template | print_prompt | self.chat_model |StrOutputParser()
        )
        # 第 10 步：给整条链加上“会话历史管理”，这样同一个 session_id 可以连续对话 #增强
        conversation_chain = RunnableWithMessageHistory(
            chain,
            get_history,
            input_messages_key="input",
            history_messages_key="chat_history"
        )
        return conversation_chain

if __name__ == '__main__':
    # session id 配置
    session_config = {
        "configurable": {
            "session_id" : "user_001"
        }
    }
    # 测试流程：传入当前问题 + 会话配置，链路内部会自动补上历史消息并生成最终回答
    res = RagService().chain.invoke({"input": "林俊杰是谁？"}, session_config)
    print(res)
