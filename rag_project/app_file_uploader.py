# 这个文件是知识库上传页面入口，负责接收 txt 文件并写入向量知识库。
import time
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv
from docx import Document
from docx.document import Document as DocxDocument
from docx.table import Table, _Cell
from docx.text.paragraph import Paragraph

load_dotenv(Path(__file__).resolve().parent / ".env")
load_dotenv(Path(__file__).resolve().parent.parent / ".env")

from retrieval.knowledge_base import KnowledgeBaseService


# 按 docx 的块级结构顺序遍历段落和表格，避免表格内容丢失。
def _iter_block_items(parent):
    if isinstance(parent, DocxDocument):
        parent_elm = parent.element.body
    elif isinstance(parent, _Cell):
        parent_elm = parent._tc
    else:
        raise TypeError("Unsupported parent type")

    for child in parent_elm.iterchildren():
        if child.tag.endswith("}p"):
            yield Paragraph(child, parent)
        elif child.tag.endswith("}tbl"):
            yield Table(child, parent)


# 把表格转换成结构化文本，尽量保留表头和每一行的数据关系。
def _table_to_text(table):
    rows = []
    for row in table.rows:
        cells = [cell.text.strip() for cell in row.cells]
        if any(cells):
            rows.append(cells)

    if not rows:
        return ""

    header = rows[0]
    data_rows = rows[1:]
    table_lines = ["表格内容："]

    if data_rows:
        for row_index, row in enumerate(data_rows, start=1):
            pairs = []
            for col_index, value in enumerate(row):
                key = header[col_index] if col_index < len(header) and header[col_index] else f"列{col_index + 1}"
                pairs.append(f"{key}：{value}")
            table_lines.append(f"第{row_index}行：{'；'.join(pairs)}")
    else:
        table_lines.append("表头：" + "；".join(value for value in header if value))

    return "\n".join(table_lines)


# 按 docx 的标题层级拆分章节，优先保留 Heading 1/2/3 语义，同时保留表格内容。
def _split_docx_sections(uploaded_file):
    document = Document(uploaded_file)
    sections = []
    heading_1 = ""
    heading_2 = ""
    heading_3 = ""
    current_lines = []
    current_content_type = "paragraph"

    def flush_section():
        if not current_lines:
            return
        content = "\n".join(line for line in current_lines if line.strip()).strip()
        if not content:
            return
        sections.append(
            {
                "heading_1": heading_1,
                "heading_2": heading_2,
                "heading_3": heading_3,
                "content": content,
                "content_type": current_content_type,
            }
        )

    for block in _iter_block_items(document):
        if isinstance(block, Paragraph):
            text = block.text.strip()
            if not text:
                continue

            style_name = block.style.name if block.style is not None else ""
            if style_name == "Heading 1":
                flush_section()
                current_lines = []
                heading_1 = text
                heading_2 = ""
                heading_3 = ""
                current_content_type = "paragraph"
            elif style_name == "Heading 2":
                flush_section()
                current_lines = []
                heading_2 = text
                heading_3 = ""
                current_content_type = "paragraph"
            elif style_name == "Heading 3":
                flush_section()
                current_lines = []
                heading_3 = text
                current_content_type = "paragraph"
            else:
                current_content_type = "paragraph" if current_content_type != "table" else current_content_type
                current_lines.append(text)
        else:
            table_text = _table_to_text(block)
            if not table_text:
                continue
            flush_section()
            current_lines = [table_text]
            current_content_type = "table"
            flush_section()
            current_lines = []
            current_content_type = "paragraph"

    flush_section()
    return sections


# 读取 txt 文件内容，统一按 utf-8 解码成字符串。
def _read_txt_content(uploaded_file):
    # getvalue() 先拿到 bytes，再按 utf-8 解码成字符串
    return uploaded_file.getvalue().decode("utf-8")


# 构建 docx 文件的入库载荷，优先按标题分块，必要时退回纯文本模式。
def _build_docx_payload(uploaded_file):
    uploaded_file.seek(0)
    sections = _split_docx_sections(uploaded_file)
    if sections:
        section_count = len(sections)
        table_count = sum(1 for section in sections if section.get("content_type") == "table")
        paragraph_count = section_count - table_count
        return {
            "mode": "sections",
            "sections": sections,
            "section_count": section_count,
            "paragraph_count": paragraph_count,
            "table_count": table_count,
        }

    uploaded_file.seek(0)
    document = Document(uploaded_file)
    text = "\n".join(paragraph.text for paragraph in document.paragraphs if paragraph.text.strip())
    return {
        "mode": "text",
        "text": text,
        "section_count": 0,
        "paragraph_count": 0,
        "table_count": 0,
    }


# 处理单个上传文件，并返回该文件的处理结果，供批量上传时逐条展示。
def _process_uploaded_file(service, uploaded_file):
    file_name = uploaded_file.name
    file_type = uploaded_file.type
    file_size = uploaded_file.size / 1024

    try:
        # 按文件类型准备入库内容，txt 走纯文本，docx 走章节拆分。
        if file_name.lower().endswith(".txt"):
            text = _read_txt_content(uploaded_file)
            result = service.upload_by_str(text, file_name)
            return {
                "file_name": file_name,
                "file_type": file_type,
                "file_size": file_size,
                "status": "warning" if "已存在" in result else "success",
                "message": result,
                "section_count": 0,
                "paragraph_count": 0,
                "table_count": 0,
            }

        docx_payload = _build_docx_payload(uploaded_file)
        if docx_payload["mode"] == "sections":
            result = service.upload_by_sections(docx_payload["sections"], file_name)
        else:
            result = service.upload_by_str(docx_payload["text"], file_name)

        return {
            "file_name": file_name,
            "file_type": file_type,
            "file_size": file_size,
            "status": "warning" if "已存在" in result else "success",
            "message": result,
            "section_count": docx_payload["section_count"],
            "paragraph_count": docx_payload["paragraph_count"],
            "table_count": docx_payload["table_count"],
        }
    except Exception as exc:
        return {
            "file_name": file_name,
            "file_type": file_type,
            "file_size": file_size,
            "status": "error",
            "message": str(exc) or exc.__class__.__name__,
            "section_count": 0,
            "paragraph_count": 0,
            "table_count": 0,
        }


# 把单个文件的处理结果展示到页面上，方便定位哪个文件失败以及失败原因。
def _render_upload_result(result):
    st.write(f"文件：{result['file_name']}")
    st.write(f"格式：{result['file_type']} | 大小：{result['file_size']:.2f} KB")

    if result["section_count"] > 0:
        st.caption(
            f"识别结果：共 {result['section_count']} 个内容块，其中正文 {result['paragraph_count']} 个，表格 {result['table_count']} 个。"
        )

    if result["status"] == "success":
        st.success(result["message"])
    elif result["status"] == "warning":
        st.warning(result["message"])
    else:
        st.error(f"上传失败：{result['message']}")


# 上传页面入口：支持批量上传 txt 和 docx 文件，并逐文件展示处理结果。
def main():
    # 添加网页标题
    st.title("知识库更新服务")

    # 文件上传组件，允许批量上传 txt 或 docx 文件
    uploaded_files = st.file_uploader(
        "请上传 TXT 或 DOCX 文件",
        type=["txt", "docx"],
        accept_multiple_files=True,
    )

    # 创建服务对象，如果对象不存在则创建，否则使用已有的对象
    # st.session_state 是一个字典，用于存储会话中的数据到内存中，可以在多个页面之间共享数据
    if "service" not in st.session_state:
        st.session_state["service"] = KnowledgeBaseService()

    if uploaded_files:
        with st.spinner("正在处理中..."):
            time.sleep(1)
            # 第 1 步：逐个处理上传文件，单个文件失败也不影响其余文件继续入库
            results = [_process_uploaded_file(st.session_state["service"], uploaded_file) for uploaded_file in uploaded_files]

        # 第 2 步：汇总本次批量上传结果，方便快速查看整体情况
        success_count = sum(1 for result in results if result["status"] == "success")
        warning_count = sum(1 for result in results if result["status"] == "warning")
        error_count = sum(1 for result in results if result["status"] == "error")
        st.subheader("上传结果")
        st.write(f"本次共处理 {len(results)} 个文件：成功 {success_count} 个，重复/跳过 {warning_count} 个，失败 {error_count} 个。")

        # 第 3 步：逐文件展示结果，明确告诉用户哪个文件失败、失败原因是什么
        for result in results:
            st.divider()
            _render_upload_result(result)

if __name__ == "__main__":
    main()
