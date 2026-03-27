from pathlib import Path


# 当前文件所在目录，也就是 rag_project 目录
BASE_DIR = Path(__file__).resolve().parent

# 记录已入库文本 md5 的文件路径
md5_path = str(BASE_DIR / "data" / "md5.txt")

# Chroma 集合名称，相当于当前知识库使用的“表名”
collection_name = "knowledge_base"

# 向量库本地持久化目录
persist_directory = str(BASE_DIR / "chroma_db")

# 文本分段后的最大长度
chunk_size = 1000

# 相邻文本分段之间保留的重叠字符数
chunk_overlap = 100

# 文本切分时优先使用的分隔符，优先按段落、换行、中文标点来切
separators = [
    "\n\n",
    "\n",
    "。",
    "，",
    "；",
    "？",
    "！",
    " ",
    "",
]

# 超过这个字符数的文本才会进入自动分段逻辑
max_split_char_number = 1000
