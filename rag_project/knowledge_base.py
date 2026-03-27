import hashlib
from datetime import datetime
from pathlib import Path

from langchain_chroma import Chroma
from langchain_community.embeddings import DashScopeEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter

# 读取配置文件中的路径、分段参数、向量库配置等信息
try:
    # 作为包导入时，使用相对导入
    from . import config_data as config
except ImportError:
    # 直接运行当前文件时，退回到普通导入
    import config_data as config

# 检查 md5
def check_md5(md5_str: str) -> bool:
    # 第 1 步：检查当前文本的 md5 是否已经存在，用于去重
    # 检查当前这段文本对应的 md5 是否已经被记录过
    md5_file = Path(config.md5_path)

    # 确保 md5 文件所在目录存在，避免首次运行时目录缺失
    md5_file.parent.mkdir(parents=True, exist_ok=True)

    if not md5_file.exists():
        # 记录 md5 的文件还不存在，说明之前还没有处理过任何内容
        md5_file.touch()
        return False

    # 逐行读取历史 md5，判断当前 md5 是否已经存在
    with md5_file.open("r", encoding="utf-8") as file_obj:
        return any(line.strip() == md5_str for line in file_obj)

# 保存 md5
def save_md5(md5_str: str) -> None:
    # 第 2 步：把本次新内容的 md5 追加保存，供下次上传时判断重复
    # 把新的 md5 追加保存到文件里，供下次去重时使用
    md5_file = Path(config.md5_path)
    md5_file.parent.mkdir(parents=True, exist_ok=True)

    with md5_file.open("a", encoding="utf-8") as file_obj:
        file_obj.write(md5_str + "\n")

# 获取字符串的 md5
def get_string_md5(input_str: str, encoding: str = "utf-8") -> str:
    # 第 3 步：先把原文本算出唯一指纹，后面靠这个判断是不是重复内容
    # 把原始字符串转换成 md5 指纹，用来判断内容是否重复
    md5_obj = hashlib.md5()

    # md5 只能处理字节数据，所以先把字符串按指定编码转成 bytes
    md5_obj.update(input_str.encode(encoding=encoding))
    return md5_obj.hexdigest()

# 知识库服务
class KnowledgeBaseService:
    """知识库服务"""
    # 构造函数
    def __init__(self) -> None:
        # 第 4 步：初始化知识库服务时，先准备好向量库存储目录和核心对象
        # 确保向量库落盘目录存在，不存在就自动创建
        Path(config.persist_directory).mkdir(parents=True, exist_ok=True)

        # 创建 Chroma 向量库对象：
        # collection_name 表示当前使用的集合名
        # embedding_function 表示把文本转换成向量所使用的模型
        # persist_directory 表示向量库在本地磁盘的存储目录
        self.chroma = Chroma(
            collection_name=config.collection_name,
            embedding_function=DashScopeEmbeddings(model="text-embedding-v4"),
            persist_directory=config.persist_directory,
        )

        # 创建文本分段器：
        # 当文本过长时，会按这里的规则切成多个小段再入库
        self.splitter = RecursiveCharacterTextSplitter(
            chunk_size=config.chunk_size,
            chunk_overlap=config.chunk_overlap,
            separators=config.separators,
            length_function=len,
        )

    # 上传接口
    def upload_by_str(self, data: str, file_name: str) -> str:
        """把一段字符串内容写入知识库"""
        # 第 5 步：先检查上传内容是否已经入过库，避免重复向量化和重复存储
        # 先计算当前文本的 md5，用来做重复检测
        md5_hex = get_string_md5(data)
        if check_md5(md5_hex):
            return "内容已存在于知识库中，请勿重复上传。"

        # 第 6 步：如果文本太长就按规则切分，否则直接把整段文本当作一个片段
        if len(data) > config.max_split_char_number:
            # 文本太长就切分
            knowledge_chunks = self.splitter.split_text(data)
        else:
            #  文本较短就直接作为一个整体入库
            knowledge_chunks = [data]

        # 第 7 步：给这次入库的数据补充来源、时间等元信息，后续检索时可以展示
        # 为每次入库准备元信息，方便后续检索时追踪来源
        # 为这次入库的数据准备元信息，后续检索时可以拿到来源和时间
        metadata = {
            "source": file_name,
            "create_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "operator": "测试",
        }

        # 第 8 步：把文本片段写进 Chroma，内部会自动做向量化并持久化到本地
        # 把文本片段和对应元信息一起写入 Chroma 向量库
        self.chroma.add_texts(
            # texts 需要是可迭代对象，比如 list
            texts=knowledge_chunks,
            # 每一个文本片段都绑定同样的 metadata
            metadatas=[metadata for _ in knowledge_chunks],
        )

        # 第 9 步：入库成功后记录 md5，避免后面重复上传同一份内容
        # 入库成功后，把 md5 保存起来，防止下次重复上传
        save_md5(md5_hex)
        return "内容已成功写入向量库。"


if __name__ == "__main__":
    # 本地测试入口：直接构造服务对象并写入一段示例文本
    service = KnowledgeBaseService()
    result = service.upload_by_str("林俊杰", "林俊杰.txt")
    print(result)
