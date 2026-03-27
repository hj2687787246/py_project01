from langchain_chroma import Chroma
import config_data as config

class VectorStoreService(object):
    """向量存储服务"""

    def __init__(self, embedding):
        # 第 1 步：接收外部传入的 embedding 模型，方便不同地方复用同一套向量库逻辑
        self.embedding = embedding

        # 第 2 步：创建 Chroma 向量库对象，并指定集合名、向量模型、落盘目录
        self.vector_store = Chroma(
            collection_name=config.collection_name,
            embedding_function=self.embedding,
            persist_directory=config.persist_directory
        )

    # 获取向量检索器
    def get_retriever(self):
        # 第 3 步：把向量库包装成 retriever，后续链式调用时只关心“给问题，取文档”
        """获取向量检索器,方便加入chain"""
        return self.vector_store.as_retriever(search_kwargs={"k": config.k})

if __name__ == '__main__':
    from langchain_community.embeddings import DashScopeEmbeddings
    retriever = VectorStoreService(DashScopeEmbeddings(model="text-embedding-v4")).get_retriever()

    result = retriever.invoke("一个典型的 RAG 流程有哪几步？")

    for doc in result:
        print(doc.page_content)
