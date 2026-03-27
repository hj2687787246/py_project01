import time
from pathlib import Path
import sys

import streamlit as st


# 当前脚本所在目录
CURRENT_DIR = Path(__file__).resolve().parent

# 项目根目录，用来兼容直接运行脚本时的导入路径
PROJECT_ROOT = CURRENT_DIR.parent

# 如果项目根目录还不在 sys.path 里，就手动补进去
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from rag_project.knowledge_base import KnowledgeBaseService


# 添加网页标题
st.title("知识库更新服务")

# 文件上传组件，只允许上传一个 txt 文件
uploaded_file = st.file_uploader(
    "请上传 TXT 文件",
    type=["txt"],
    accept_multiple_files=False,
)

# 创建服务对象，如果对象不存在则创建，否则使用已有的对象
# st.session_state 是一个字典，用于存储会话中的数据到内存中，可以在多个页面之间共享数据
if "service" not in st.session_state:
    st.session_state["service"] = KnowledgeBaseService()

if uploaded_file is not None:
    # 第 1 步：先拿到用户上传文件的基础信息，方便页面展示
    # 提取文件的信息
    file_name = uploaded_file.name
    file_type = uploaded_file.type
    file_size = uploaded_file.size / 1024

    st.subheader(f"文件名：{file_name}")
    st.write(f"格式：{file_type} | 大小：{file_size:.2f} KB")

    # getvalue() 先拿到 bytes，再按 utf-8 解码成字符串
    text = uploaded_file.getvalue().decode("utf-8")

    with st.spinner("正在处理中..."):
        time.sleep(1)
        # 第 2 步：把文本内容和文件名交给知识库服务，完成切分、向量化、入库
        result = st.session_state["service"].upload_by_str(text, file_name)
        # 第 3 步：把入库结果回显到页面上，提示用户是否成功
        st.write(result)
