from pathlib import Path

import streamlit as st
from dotenv import load_dotenv

from app_file_uploader import main as uploader_main
from data import settings
from data.session_store import create_session_id, delete_session, list_sessions, load_session, save_session
from generation.rag_chat import RagService
from retrieval.history_store import delete_message_history

load_dotenv(Path(__file__).resolve().parent / ".env")
load_dotenv(Path(__file__).resolve().parent.parent / ".env")


# 聊天页面入口：负责初始化会话、渲染页面，并驱动 RAG 对话链路。
def main():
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

    # 禁用浏览器滚动锚定，避免聊天页在临界高度时反复修正滚动位置。
    st.markdown(
        """
        <style>
        html, body, [data-testid="stAppViewContainer"], .main {
            overflow-anchor: none;
        }
        html {
            overflow-y: scroll;
        }
        .chat-page-hero {
            padding: 0.2rem 0 1rem 0;
            border-bottom: 1px solid rgba(250, 250, 250, 0.08);
            margin-bottom: 1rem;
        }
        .chat-page-title {
            font-size: 1.6rem;
            font-weight: 700;
            color: rgb(250, 250, 250);
            margin-bottom: 0.2rem;
        }
        .chat-page-subtitle {
            font-size: 0.95rem;
            color: rgba(250, 250, 250, 0.68);
            margin-bottom: 0.6rem;
        }
        .chat-page-meta {
            font-size: 0.85rem;
            color: rgba(250, 250, 250, 0.58);
        }
        .sidebar-note {
            font-size: 0.82rem;
            color: rgba(250, 250, 250, 0.55);
            line-height: 1.5;
            margin-bottom: 0.35rem;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )

    # 渲染聊天页头部信息，让主内容区更接近完整产品页。
    st.markdown(
        f"""
        <div class="chat-page-hero">
            <div class="chat-page-title">AI智能伙伴</div>
            <div class="chat-page-subtitle">当前页面用于对话交流，也可以结合知识库内容一起回答问题。</div>
            <div class="chat-page-meta">当前会话：{st.session_state.session_id}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # 回显当前会话里的历史消息。
    for message in st.session_state.messages:
        st.chat_message(message["role"]).write(message["content"])

    # 侧边栏负责管理会话列表、流式开关和伙伴设定。
    with st.sidebar:
        st.subheader("对话面板")

        # 点击后先保存当前会话，再创建一个新的空白会话。
        if st.button("新建会话", width="stretch", icon="🆕", type="primary"):
            has_user_message = any(message["role"] == "user" for message in st.session_state.messages)
            if has_user_message:
                save_session(_build_snapshot())
            st.session_state.messages = [{"role": "assistant", "content": settings.default_assistant_message}]
            st.session_state.session_id = create_session_id()
            # 重新渲染页面，确保会话列表更新
            st.rerun()

        # 控制后续回复使用流式还是非流式输出。
        st.caption("回复设置")
        st.toggle("流式输出", key="stream")

        # 渲染可加载和删除的历史会话列表。
        st.divider()
        st.caption("历史会话")
        for session_name in list_sessions():
            session_label = f"{session_name}" if session_name == st.session_state.session_id else session_name
            col1, col2 = st.columns([4, 1])
            with col1:
                if st.button(
                    session_label,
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
                if st.button("", icon="🗑️", width="stretch", key=f"delete_{session_name}"):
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
        st.caption("伙伴设定")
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

    # 流式分支使用 write_stream 输出；非流式分支一次性写完整答案。
    if st.session_state.stream:
        # 缓存流式分片，便于在页面输出后拼回完整答案。
        ai_res_list = []

        def capture(generator, cache_list):
            for chunk in generator:
                if not chunk:
                    continue
                cache_list.append(chunk)
                yield chunk
        # 把分片流式输出到页面。
        st.chat_message("assistant").write_stream(capture(response, ai_res_list))
        # 把分片拼回完整答案。
        ai_reply = "".join(ai_res_list)
    else:
        ai_reply = response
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


# 应用入口：使用 Streamlit 官方顶部导航承载聊天页和知识库页。
def run_app():
    st.set_page_config(
        page_title="AI智能伙伴",
        page_icon="🤗",
        layout="wide",
        initial_sidebar_state="expanded",
        menu_items={},
    )

    pg = st.navigation(
        [
            st.Page(main, title="对话", icon="🤗", url_path="chat"),
            st.Page(uploader_main, title="知识库", icon="📚", url_path="knowledge-base"),
        ],
        position="top",
    )
    pg.run()


# 直接运行当前文件时，启动聊天页面。
if __name__ == "__main__":
    run_app()
