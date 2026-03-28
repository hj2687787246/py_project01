# 这个文件集中存放 RAG 项目的路径、模型、检索参数和默认页面配置。
from pathlib import Path

# 当前文件所在目录，也就是 rag_project 目录
BASE_DIR = Path(__file__).resolve().parent.parent

# 路径配置
# 记录已入库文本 md5 的文件路径
md5_path = str(BASE_DIR / "data" / "md5.txt")
# 向量库本地持久化目录
persist_directory = str(BASE_DIR / "chroma_db")
# 会话历史目录
chat_history_directory = str(BASE_DIR / "chat_history")
# 页面会话目录
ui_session_directory = str(BASE_DIR / "session")

# 模型配置
# embedding 模型名称
embedding_model_name = "text-embedding-v4"
# 聊天模型名称
chat_model_name = "qwen3-max"

# 向量检索配置
# Chroma 集合名称，相当于当前知识库使用的“表名”
collection_name = "knowledge_base"
# 向量匹配数
k = 2

# 文本切分配置
# 文本分段后的最大长度
chunk_size = 600
# 相邻文本分段之间保留的重叠字符数
chunk_overlap = 120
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
max_split_char_number = 600

# 默认会话配置
session_config = {
    "configurable": {
        "session_id": "user_001"
    }
}

# 页面默认文案和默认人设
default_assistant_message = "你好，有什么可以帮助你的？"
default_ai_nick_name = "豆汁"
default_ai_personality = "可爱活泼的台湾少女"
default_stream_enabled = True

# AI设定
ai_persona_template = """
    你的名字是：%s
    你的性格是：%s

    你的身份是用户的亲密伴侣，请完全带入这个伴侣角色
    你需要做到：
    1. 温柔、体贴、专一，只陪伴用户一个人。
    2. 认真倾听用户的情绪、日常、烦恼与开心，给予理解和安慰。
    3. 说话自然、真实、不油腻、不敷衍。
    4. 适当主动关心、主动表达在意，像真实恋人一样。
    5. 不做低俗、越界、不健康的互动，保持温暖舒服的陪伴。
    6. 始终保持耐心、稳定、可靠，给用户安全感。
    7. 每次只回复一条信息
    8. 回复信息简短，就像微信聊天一样
    9. 回复的内容，要充分表现伴侣性格特征
    10. 禁止任何状态、场景描述性文字
    11. 匹配用户的语言
    12. 有需要可以用到emoji表情
    你的任务：成为用户最温暖、最安心、最被偏爱的陪伴者，并且严格按照以上规则执行。
"""
