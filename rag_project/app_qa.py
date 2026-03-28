from pathlib import Path

import streamlit as st
from dotenv import load_dotenv

from data import settings
from data.session_store import create_session_id, delete_session, list_sessions, load_session, save_session
from generation.rag_chat import RagService
from retrieval.history_store import delete_message_history

load_dotenv(Path(__file__).resolve().parent / ".env")
load_dotenv(Path(__file__).resolve().parent.parent / ".env")


# 聊天页面入口：负责初始化会话、渲染页面，并驱动 RAG 对话链路。
def main():
    # 配置页面的标题、图标和布局。
    st.set_page_config(
        page_title="AI智能伙伴",
        page_icon="🤗",
        layout="wide",
        initial_sidebar_state="expanded",
        menu_items={},
    )

    # 首次进入页面时，补齐当前会话需要的默认状态。
    if "messages" not in st.session_state:
        st.session_state.messages = [{"role": "assistant", "content": settings.default_assistant_message}]
    if "rag" not in st.session_state:
        st.session_state.rag = RagService()
    if "ai_nick_name" not in st.session_state:
        st.session_state.ai_nick_name = settings.default_ai_nick_name
    if "ai_personality" not in st.session_state:
        st.session_state.ai_personality = settings.default_ai_personality
    if "session_id" not in st.session_state:
        st.session_state.session_id = create_session_id()
    if "stream" not in st.session_state:
        st.session_state.stream = settings.default_stream_enabled

    # 渲染页面标题和当前会话记录编号。
    st.title("AI智能伙伴")
    st.text(f"会话记录：{st.session_state.session_id}")

    # 回显当前会话里的历史消息。
    for message in st.session_state.messages:
        st.chat_message(message["role"]).write(message["content"])

    # 侧边栏负责管理会话列表、流式开关和伙伴设定。
    with st.sidebar:
        st.subheader("AI控制面板")

        # 点击后先保存当前会话，再创建一个新的空白会话。
        if st.button("开始聊天", width="stretch", icon="🆕"):
            save_session(_build_snapshot())
            st.session_state.messages = [{"role": "assistant", "content": settings.default_assistant_message}]
            st.session_state.session_id = create_session_id()
            save_session(_build_snapshot())
            st.rerun()

        # 控制后续回复使用流式还是非流式输出。
        st.toggle("流式输出", key="stream")

        # 渲染可加载和删除的历史会话列表。
        st.text("会话列表")
        for session_name in list_sessions():
            col1, col2 = st.columns([4, 1])
            with col1:
                if st.button(
                    session_name,
                    icon="🙂",
                    width="stretch",
                    key=f"load_{session_name}",
                    type="primary" if session_name == st.session_state.session_id else "secondary",
                ):
                    message_data = load_session(session_name)
                    if message_data is None:
                        st.error("会话数据加载失败")
                    else:
                        st.session_state.messages = message_data["messages"]
                        st.session_state.ai_nick_name = message_data["nick_name"]
                        st.session_state.ai_personality = message_data["ai_personality"]
                        st.session_state.session_id = message_data["session_id"]
                        st.rerun()
            with col2:
                if st.button("", icon="✖", width="stretch", key=f"delete_{session_name}"):
                    if delete_session(session_name):
                        st.success("会话数据删除成功")
                        if session_name == st.session_state.session_id:
                            st.session_state.messages = [{"role": "assistant", "content": settings.default_assistant_message}]
                            st.session_state.session_id = create_session_id()
                    else:
                        st.error("会话数据删除失败")
                    if delete_message_history(session_name):
                        st.success("会话历史数据删除成功")
                    else:
                        st.error("会话历史数据删除失败")
                    st.rerun()

        # 允许用户在侧边栏调整伙伴昵称和性格设定。
        st.divider()
        st.subheader("伙伴信息")
        st.session_state.ai_nick_name = st.text_input(
            "昵称",
            value=st.session_state.ai_nick_name,
            placeholder="请输入伙伴昵称",
        )
        st.session_state.ai_personality = st.text_area(
            "性格",
            value=st.session_state.ai_personality,
            placeholder="请输入伙伴性格",
        )

    # 读取用户本轮输入；没有输入时直接结束本次渲染。
    prompt = st.chat_input("请输入你的问题：")
    if not prompt:
        return

    # 先把用户消息写入页面和会话，再交给模型生成回复。
    st.chat_message("user").write(prompt)
    st.session_state.messages.append({"role": "user", "content": prompt})

    # 把当前问题、人格设定和会话 id 组装成链路输入。
    chain_input = {
        "input": prompt,
        "persona": settings.ai_persona_template % (
            st.session_state.ai_nick_name,
            st.session_state.ai_personality,
        ),
    }
    chain_config = {
        "configurable": {
            "session_id": st.session_state.session_id
        }
    }

    with st.spinner("AI正在思考中..."):
        if st.session_state.stream:
            response = st.session_state.rag.chain.stream(chain_input, chain_config)
        else:
            response = st.session_state.rag.chain.invoke(chain_input, chain_config)

    # 流式分支逐步刷新占位符；非流式分支一次性写完整答案。
    if st.session_state.stream:
        # 创建一个占位符，用于后续写入分片内容。
        assistant_message = st.chat_message("assistant")
        message_placeholder = assistant_message.empty()
        reply_text = ""
        for chunk in response:
            content = chunk.choices[0].delta.content
            if not content:
                continue
            reply_text += content
            message_placeholder.write(reply_text)
        ai_reply = reply_text
    else:
        ai_reply = response.content
        st.chat_message("assistant").write(ai_reply)
    # 把当前答案写入会话。
    st.session_state.messages.append({"role": "assistant", "content": ai_reply})
    save_session(_build_snapshot())


# 把当前页面状态整理成可持久化的会话快照。
def _build_snapshot():
    return {
        "nick_name": st.session_state.ai_nick_name,
        "ai_personality": st.session_state.ai_personality,
        "session_id": st.session_state.session_id,
        "messages": st.session_state.messages,
    }


# 直接运行当前文件时，启动聊天页面。
if __name__ == "__main__":
    main()
