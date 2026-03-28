# 这个文件负责长期聊天历史的本地文件存储与读取。
import json
import os
from typing import Sequence

from langchain_core.chat_history import BaseChatMessageHistory
from langchain_core.messages import BaseMessage, message_to_dict, messages_from_dict

from data import settings


# 长期会话记忆
# key就是session，value就是InMemoryChatMessageHistory类对象
# 实现通过会话id获取InMemoryChatMessageHistory
def get_history(session_id):
    # 第 1 步：根据 session_id 返回对应的历史记录对象
    # 这样同一个用户下次提问时，还能接着之前的对话继续
    return FileChatMessageHistory(session_id, settings.chat_history_directory)


# message_to_dict: 单个消息对象（BaseMessage类实例） —> 字典
# messages_from_dict：[字典，字典...] -> [消息，消息...]
# AIMessage、HumanMessages、SystemMessage 都是BaseMessage的子类
class FileChatMessageHistory(BaseChatMessageHistory):
    def __init__(self, session_id, storage_path):
        self.session_id = session_id # 会话id
        self.storage_path = storage_path #不同会话记忆id的存储文件，所在的文件夹路径
        # 完整的文件路径
        self.file_path = os.path.join(self.storage_path, self.session_id)
        # 确保文件夹是存在的
        os.makedirs(os.path.dirname(self.file_path), exist_ok=True)

    # 添加新消息
    def add_messages(self, messages: Sequence[BaseMessage]) -> None:
        # 第 2 步：先把历史消息读出来，再把本次新增消息拼接进去
        # Sequence序列 类似list，tuple messages为继承的已有的消息列表
        all_messages = list(self.messages)
        all_messages.extend(messages)
        # 为了方便，可以将BaseMessage消息转换为字典，借用json模块以json字符串写入文件
        # 官方message_to_dict：单个消息对象 BaseMessage类实例转换为字典
        new_message = [message_to_dict(message) for message in all_messages]
        # 第 3 步：把最新完整会话覆盖写回本地文件，保证磁盘里和内存里一致
        # 将数据写入文件
        with open(self.file_path, "w", encoding="utf-8") as f:
            json.dump(new_message, f)

    @property      # @property装饰器将messages方法变成成员属性用
    # 获取会话历史
    def messages(self) -> list[BaseMessage]:
        # 当前文件内： list[字典]
        try:
            with open(self.file_path, "r", encoding="utf-8") as f:
                messages_data = json.load(f)
                # 第 4 步：从 json 字典恢复成 LangChain 能识别的消息对象列表
                # messages_from_dict将[字典，字典...] -> [消息，消息...]
                return messages_from_dict(messages_data)
        except FileNotFoundError:
            return []

    # 清空会话
    def clear(self) -> None:
        # 第 5 步：清空会话历史，本质上就是把文件内容重置为空列表
        with open(self.file_path, "w", encoding="utf-8") as f:
            json.dump([], f)

# 删除会话
def delete_message_history(session_id):
    file_path = _get_chat_history_path(session_id)
    # 判断文件是否存在
    if not os.path.exists(file_path):
        return False

    # 删除文件
    os.remove(file_path)
    return True

# 获取文件路径
def _get_chat_history_path(session_id):
    return os.path.join(settings.chat_history_directory, session_id)