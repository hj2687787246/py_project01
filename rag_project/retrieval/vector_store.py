# 这个文件负责创建和提供向量检索器，供 RAG 问答时检索相关资料。
from langchain_chroma import Chroma

from data import settings


class VectorStoreService(object):
    """向量存储服务"""

    def __init__(self, embedding):
        # 第 1 步：接收外部传入的 embedding 模型，方便不同地方复用同一套向量库逻辑
        self.embedding = embedding
        # 第 2 步：创建 Chroma 向量库对象，并指定集合名、向量模型、落盘目录
        self.vector_store = Chroma(
            collection_name=settings.collection_name,
            embedding_function=self.embedding,
            persist_directory=settings.persist_directory
        )

    # 获取向量检索器
    def get_retriever(self):
        # 第 3 步：把向量库包装成 retriever，后续链式调用时只关心“给问题，取文档”
        return self.vector_store.as_retriever(search_kwargs={"k": settings.k})
