# rag_project

这个项目现在已经收成比较简单的结构了，按 `数据 / 检索 / 生成` 来看就行，不用再去理解一堆大项目分层。

## 先说怎么用

如果你要启动聊天页面，运行：

```bash
streamlit run .\rag_project\app_qa.py
```

如果你要往知识库里传 txt 内容，运行：

```bash
streamlit run .\rag_project\app_file_uploader.py
```

## 最值得先看的文件

如果过一段时间你自己回来再看，建议按这个顺序看：

1. [app_qa.py](/D:/Develop/Python-Project/py_project01/rag_project/app_qa.py)
2. [app_file_uploader.py](/D:/Develop/Python-Project/py_project01/rag_project/app_file_uploader.py)
3. [data/settings.py](/D:/Develop/Python-Project/py_project01/rag_project/data/settings.py)
4. [retrieval/knowledge_base.py](/D:/Develop/Python-Project/py_project01/rag_project/retrieval/knowledge_base.py)
5. [generation/rag_chat.py](/D:/Develop/Python-Project/py_project01/rag_project/generation/rag_chat.py)

看完这几个文件，基本就知道这个项目怎么跑了。

## 目录怎么理解

- `app_qa.py`
  聊天页面入口，页面上的会话、侧边栏、聊天展示都在这里。
- `app_file_uploader.py`
  上传知识库页面入口，负责把 txt 文件内容送进知识库。
- `data/`
  放配置、默认值、页面自己的会话文件。
- `retrieval/`
  放知识入库、向量检索、聊天历史记录。
- `generation/`
  放 Prompt、模型调用、RAG 问答生成。

## 以后想改东西，看这里

- 想改页面展示、按钮、输入框：看 `app_qa.py` 或 `app_file_uploader.py`
- 想改知识库入库逻辑：看 `retrieval/knowledge_base.py`
- 想改向量检索：看 `retrieval/vector_store.py`
- 想改长期聊天历史：看 `retrieval/history_store.py`
- 想改 Prompt、人设、生成流程：看 `generation/rag_chat.py`
- 想改模型名、目录路径、默认值：看 `data/settings.py`

## 这个项目现在的主线

你可以把它理解成只有三步：

1. `data`
   提供配置和本地文件路径
2. `retrieval`
   负责把资料放进知识库，并且在提问时取回相关资料
3. `generation`
   把“用户问题 + 检索结果 + 历史记录 + 人设”交给模型生成最终回答

这样看会比“应用层、服务层、基础设施层”更适合这个小项目。
