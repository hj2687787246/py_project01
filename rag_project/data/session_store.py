# 这个文件负责页面会话记录的本地保存、读取、列出和删除。
import datetime
import json
import os

from data import settings


# 获取会话标识
def create_session_id():
    return datetime.datetime.now().strftime("%Y-%m-%d_%H-%M-%S")


# 保存会话
def save_session(snapshot: dict):
    session_id = snapshot.get("session_id")
    if not session_id:
        return

    # 如果session目录不存在，则创建
    if not os.path.exists(settings.ui_session_directory):
        os.mkdir(settings.ui_session_directory)

    # 保存会话数据信息
    with open(_get_file_path(session_id), "w", encoding="utf-8") as f:
        json.dump(snapshot, f, ensure_ascii=False, indent=2)


# 获取会话列表
def list_sessions():
    # 初始化一个会话列表用于存储
    session_list = []
    # 判断文件夹是否存在
    if os.path.exists(settings.ui_session_directory):
        # 获取文件列表
        file_list = os.listdir(settings.ui_session_directory)
        # 遍历文件列表
        for file_name in file_list:
            # 判断文件名是否以.json结尾
            if file_name.endswith(".json"):
                # 从文件名中获取会话名称
                session_list.append(file_name[:-5])

    # 降序排序
    session_list.sort(reverse=True)
    return session_list


# 加载指定会话
def load_session(session_id):
    file_path = _get_file_path(session_id)
    # 判断文件是否存在
    if not os.path.exists(file_path):
        return None

    with open(file_path, encoding="utf-8") as f:
        return json.load(f)


# 删除指定会话
def delete_session(session_id):
    file_path = _get_file_path(session_id)
    # 判断文件是否存在
    if not os.path.exists(file_path):
        return False

    # 删除文件
    os.remove(file_path)
    return True

# 获取文件路径
def _get_file_path(session_id):
    return os.path.join(settings.ui_session_directory, f"{session_id}.json")
