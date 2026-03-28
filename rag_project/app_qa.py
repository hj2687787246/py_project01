# 这个文件是聊天页面入口，负责页面展示、会话管理，以及调用 RAG 问答链路。
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent / ".env")
load_dotenv(Path(__file__).resolve().parent.parent / ".env")

from data import settings
from data.session_store import create_session_id, delete_session, list_sessions, load_session, save_session
from generation.rag_chat import RagService


def main():
    # 解决新建会话问题
    print("重新执行此页面，渲染页面")

    # 页面配置
    st.set_page_config(
        # 网页标题
        page_title="AI智能伙伴",
        # 网页图标
        page_icon="😠",
        # 布局 wide：沾满整个区域
        layout="wide",
        # 控制侧边栏的状态
        initial_sidebar_state="expanded",
        menu_items={}
    )

    # 初始化聊天 如果会话中不存在messages这个存储项，就新建一个
    if "messages" not in st.session_state:
        st.session_state.messages = [{"role": "assistant", "content": settings.default_assistant_message}]
    # RAG服务
    if "rag" not in st.session_state:
        st.session_state["rag"] = RagService()
    # 伴侣信息
    if "ai_nick_name" not in st.session_state:
        st.session_state.ai_nick_name = settings.default_ai_nick_name
    # 伴侣性格
    if "ai_personality" not in st.session_state:
        st.session_state.ai_personality = settings.default_ai_personality
    # 会话信息表示
    if "session_id" not in st.session_state:
        st.session_state.session_id = create_session_id()
    # 是否流式输出
    if "stream" not in st.session_state:
        st.session_state.stream = settings.default_stream_enabled

    # 大标题
    st.title("AI智能伙伴")
    # logo
    st.logo("🆘")
    # 展示聊天信息
    st.text(f"会话记录：{st.session_state.session_id}")

    # 展示聊天记录
    for message in st.session_state.messages:
        # message : [{"role": "user", "content": prompt},{"role": "assistant", "content": ai_reply}]
        # 遍历展示所有消息
        st.chat_message(message["role"]).write(message["content"])

    # 侧边栏
    # st.sidebar.subheader("伴侣信息")
    # st.sidebar.text("豆汁")
    with st.sidebar:
        st.subheader("AI控制面板")
        # 新建会话
        if st.button("开始聊天", width="stretch", icon="🤗"):
            # 保存当前会话
            save_session(_build_snapshot())
            if st.session_state.messages:
                # 清空会话
                st.session_state.messages = []
                # 获取当前会话ID 并且赋值给session_id
                st.session_state.session_id = create_session_id()
                # 保存当前会话
                save_session(_build_snapshot())
                # 重置页面
                st.rerun()

        # 展示会话列表
        st.text("会话列表")
        # 遍历会话列表
        for session_name in list_sessions():
            # 展示会话名称
            col1, col2 = st.columns([4, 1])
            # 会话名称
            with col1:
                # 三元运算符：如果条件满足则返回第一个值，否则返回第二个值。语法：值1 if 条件 else 值2
                if st.button(session_name, icon="😼", width="stretch", key=f"load_{session_name}", type="primary" if session_name == st.session_state.session_id else "secondary"):
                    # 加载会话
                    message_data = load_session(session_name)
                    if message_data is None:
                        st.error("会话数据加载失败")
                    else:
                        # 会话
                        st.session_state.messages = message_data["messages"]
                        # 昵称
                        st.session_state.ai_nick_name = message_data["nick_name"]
                        # 性格
                        st.session_state.ai_personality = message_data["ai_personality"]
                        # 描述
                        st.session_state.session_id = message_data["session_id"]
                        # 重置页面
                        st.rerun()
            with col2:
                if st.button("", icon="❌️", width="stretch", key=f"delete_{session_name}"):
                    # 删除会话
                    if delete_session(session_name):
                        st.success("会话数据删除成功")
                        if session_name == st.session_state.session_id:
                            # 清空会话数据
                            st.session_state.messages = []
                            # 创建新的会话
                            st.session_state.session_id = create_session_id()
                    else:
                        st.error("会话数据删除失败")
                    # 重置页面
                    st.rerun()

        # 分割线
        st.divider()
        # 伴侣信息
        st.subheader("伴侣信息")
        # 输入框
        ai_nick_name = st.text_input("昵称", value=st.session_state.ai_nick_name, placeholder="请输入伴侣昵称")
        if ai_nick_name:
            # 保存伴侣昵称到session中去
            st.session_state.ai_nick_name = ai_nick_name
        # 富文本输入框
        ai_personality = st.text_area("性格", value=st.session_state.ai_personality, placeholder="请输入伴侣性格")
        if ai_personality:
            # 保存伴侣性格到session中去
            st.session_state.ai_personality = ai_personality

    # 输入框
    prompt = st.chat_input("请输入你的问题：")
    if prompt:
        # chat_message("user")用户输入 .write(prompt)输出在页面上展示
        st.chat_message("user").write(prompt)
        print("----------->调用ai大模型的提示词：", prompt)
        # 保存用户问题到  st.session_state.messages列表 也就是session中保存
        st.session_state.messages.append({"role": "user", "content": prompt})

        # 与AI大模型进行交互
        with st.spinner("AI正在思考中..."):
            response = st.session_state["rag"].chain.invoke(
                {
                    "input": prompt,
                    "persona": settings.ai_persona_template % (st.session_state.ai_nick_name, st.session_state.ai_personality)
                },
                {
                    "configurable": {
                        "session_id": st.session_state.session_id
                    }
                }
            )

        if st.session_state.stream:
            # 流式输出
            # 创建一个空的组件st.empty()，用于展示AI大模型返回的结果
            ai_reply = st.empty()
            # 创建一个空的字符串，用于拼接AI大模型返回的结果
            reply_text = ""
            # 遍历AI大模型返回的结果
            for chunk in response:
                # 获取AI大模型返回的结果
                content = chunk.choices[0].delta.content
                # 拼接AI大模型返回的结果
                reply_text += content
                # 将AI大模型返回的结果，显示在先前空的组件上 实现流式输出，每次获得一个结果就拼接后显示一个结果，直到获得完整结果，避免用户等待
                ai_reply.chat_message("assistant").write(reply_text)

            # 保存AI大模型返回的结果 reply_text为完整的结果
            st.session_state.messages.append({"role": "assistant", "content": reply_text})
        else:
            # 非流式输出
            # 获取AI大模型返回的结果
            ai_reply = response.choices[0].message.content
            print("<-----------ai大模型返回的结果：", ai_reply)
            # 将AI大模型返回的结果，显示在页面上
            st.chat_message("assistant").write(ai_reply)
            # 保存AI大模型返回的结果
            st.session_state.messages.append({"role": "assistant", "content": ai_reply})

        # 保存当前会话
        save_session(_build_snapshot())
        print("当前会话中的所有消息：", st.session_state.messages)

# 会话快照
def _build_snapshot():
    return {
        "nick_name": st.session_state.ai_nick_name,
        "ai_personality": st.session_state.ai_personality,
        "session_id": st.session_state.session_id,
        "messages": st.session_state.messages
    }


if __name__ == "__main__":
    main()
