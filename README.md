# 智核商城智能客服

用自然语言咨询商品、发票、会员权益和售后政策。每条答复都可以展开引用，核对知识库文件、原文位置和检索距离。

[作业一 · 系统运行截图](screenshots/作业一)　[作业二 · 三项练习对照](screenshots/作业二)　[知识库](app/knowledge_base)

## 运行效果

![Streamlit 智能客服首页](screenshots/作业一/01%20Streamlit%20主页面.png)

| RAG 多轮问答与售后原文 | Chroma 的 `embedding_metadata` 数据 |
| --- | --- |
| [![多轮对话](screenshots/作业一/02%20RAG%20知识库对话.png)](screenshots/作业一/02%20RAG%20知识库对话.png) | [![数据库内容](screenshots/作业一/03%20Chroma%20embedding_metadata.png)](screenshots/作业一/03%20Chroma%20embedding_metadata.png) |

## 本地启动

使用 Python 3.11。Windows 下双击 [启动客服.cmd](启动客服.cmd) 即可建立虚拟环境、安装依赖、准备模型并启动前后端。首次运行需要联网下载依赖和约 96 MB 的 BGE 权重。服务启动后打开 [客服页面](http://127.0.0.1:8501)，在 [接口文档](http://127.0.0.1:8000/docs) 中可测试后端。按 `Ctrl+C` 结束运行。

也可以在项目根目录用 PowerShell 启动。

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe run.py
```

**回答模式**

- 截图使用本机已登录的 Codex CLI 和 `gpt-6.3-astra`。生成回答时将本轮问题、最近三轮对话和召回资料送交该模型，向量编码和数据库查询均在本机进行。
- 使用生成模式需要本机的 `codex` 命令和对应模型权限，可通过 `codex login status` 检查登录状态。配置项见 [.env.example](.env.example)，修改时复制为本地 `.env`。可用 `CHAT_MODEL` 选择当前账号可用的模型。
- 未找到 Codex 时页面切换到“知识库原文检索”。也可设置 `CHAT_PROVIDER=extractive` 直接查看召回原文。此模式无需在线生成服务，页面有明确标识。

### 对话示例

1. 选择“换一组”中的“延保服务”，询问上周买的笔记本还能否办理延保、可以延长多久。
2. 继续追问意外摔坏电脑能否免费修。
3. 展开回答下方的引用，核对《产品售后服务手册》第 1 页“七、延保服务”。

## 系统结构

| 模块 | 实现 |
| --- | --- |
| [Streamlit 前端](frontend/streamlit_app.py) | 推荐提问、自由输入、切换会话、原文展开和清空会话 |
| [FastAPI 后端](app/main.py) | 参数校验、状态查询、同步问答、SSE 事件与会话重置 |
| [知识库加载](app/rag/knowledge_base.py) | TXT 和 Markdown 按行读取，Word 按段落读取，PDF 按页读取 |
| [向量检索](app/rag/vector_store.py) | BAAI/bge-small-zh-v1.5 生成 512 维向量，Chroma 按余弦距离检索 |
| [多轮问答](app/services/rag_service.py) | 同一会话保留最近三轮，用 LangChain 组装问题、历史与检索上下文 |
| [知识同步](app/sync_kb.py) | 根据文件名、位置和内容生成稳定 ID，未变化的条目复用已有向量 |

[正式库](app/sync_kb.py)使用 `app/chroma_db` 中的 `knowledge` 集合。启动时自动同步。当前 89 条知识分别来自 9 条 FAQ、13 条产品资料、6 条会员权益、1 页售后手册和 60 段公司简介。

### 接口

| 方法 | 路径 | 用途 |
| --- | --- | --- |
| GET | `/health` | 查看知识条数、文件分布、模型和会话配置 |
| GET | `/api/search?q=怎么退货？&top_k=2` | 直接检索，返回 `text`、`distance`、`id` 和 `metadata` |
| POST | `/api/chat` | 发送 `session_id` 和 `message`，返回答复和来源 |
| POST | `/api/chat/stream` | 按顺序发送来源、回答段落、完成事件，异常时返回错误事件 |
| POST | `/api/chat/reset` | 只重置指定的 `session_id` |

## 三项练习

所有练习均使用独立目录 `app/chroma_db_test`。以下命令在项目根目录执行。

```powershell
.\.venv\Scripts\python.exe scripts\prepare_model.py
.\.venv\Scripts\python.exe app\test_chroma_basic.py
.\.venv\Scripts\python.exe app\test_rag_full.py
.\.venv\Scripts\python.exe app\test_kb_update.py
```

| 练习 | 修改前 | 修改后 | 验证结果 |
| --- | --- | --- | --- |
| 1 · Chroma 增删查 | [写入并检索](screenshots/作业二/01%20练习一%20删除前查询.png) | [删除并重启](screenshots/作业二/02%20练习一%20删除后与重启验证.png) | `practice_kb` 中写入 3 条，查询返回 2 条，首条为退货政策。删除换货政策后新进程读回 2 条 |
| 2 · 返回元数据 | [原始字段](screenshots/作业二/03%20练习二%20修改前检索.png) | [新增 metadata](screenshots/作业二/04%20练习二%20返回元数据.png) | 同一批 87 条资料、同一提问，前两条的 ID 和距离不变，结果均带 `source=knowledge_base` 与 `type=faq` |
| 3 · 更新 FAQ | [87 条](screenshots/作业二/05%20练习三%20更新前检索.png) | [89 条](screenshots/作业二/06%20练习三%20更新后检索.png) | 新增的寄回时限与延保问题分别首位命中第 8、9 行，原发票问题仍首位命中第 4 行 |

练习一、三均支持 `--step before` 和 `--step after` 分步执行。练习三按要求依次调用 `vs.clear()`、`kb.load_from_directory()`、`vs.add_documents(...)`。重跑时先在练习目录恢复 7 条 FAQ 的基线，再读取正式目录的 9 条 FAQ，保留正式文件。

练习二截图拍摄时尚未追加两条问答。可查看 [原始检索代码](https://github.com/penpenguin1412/zhihe-rag-service/tree/before-metadata) 和 [加入 metadata 后的代码](https://github.com/penpenguin1412/zhihe-rag-service/tree/before-faq)。主分支已包含两条新 FAQ，直接执行 `test_rag_full.py` 会读取全部 89 条。

## 验证数据

```powershell
.\.venv\Scripts\python.exe -m app.sync_kb
.\.venv\Scripts\python.exe scripts\inspect_chroma.py
.\.venv\Scripts\python.exe -m pytest -q
```

`inspect_chroma.py` 以只读方式打开 `app/chroma_db/chroma.sqlite3`。本项目每条向量记录有正文、文件名、位置、单位、来源和类型六个字段，因此 89 条向量在 `embedding_metadata` 中对应 534 行。需要表格视图时，可用 SQLite 数据库浏览器打开该文件并查看同名表。

自动化测试使用本地 BGE 和独立 Chroma 集合，涵盖文档解析、向量维度、重复同步、检索排序、参数校验、会话隔离、引用和 SSE 事件。
