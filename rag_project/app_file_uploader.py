# 这个文件是知识库上传页面入口，负责接收 txt 文件并写入向量知识库。
import time
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent / ".env")
load_dotenv(Path(__file__).resolve().parent.parent / ".env")

from retrieval.knowledge_base import KnowledgeBaseService


def main():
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

if __name__ == "__main__":
    main()
