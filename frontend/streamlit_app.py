"""智核商城的 Streamlit 客服界面。页面只通过 HTTP 与 FastAPI 交互。"""

import base64
import html
import json
import re
import sys
from pathlib import Path
from uuid import uuid4

import requests
import streamlit as st

FRONT = Path(__file__).resolve().parent
if str(FRONT.parent) not in sys.path:
    sys.path.insert(0, str(FRONT.parent))

from app.config import API_URL, CODEX_TIMEOUT
from app.rag.excerpt import relevant_text

ASSETS = FRONT / "assets"
st.set_page_config(
    page_title="智核商城 · 智能客服",
    page_icon="💬",
    layout="wide",
    initial_sidebar_state="auto",
)

SAMPLES = [
    ("退换售后", "退货有什么条件？几天内需要寄回？", "return"),
    ("商品选购", "小米 17 Pro 的价格和电池容量是多少？", "phone"),
    ("会员权益", "会员生日当天消费 200 元能积多少分？", "gift"),
    ("订单发票", "怎么申请电子发票，多久能收到？", "receipt"),
    ("延保服务", "我上周买的笔记本还能办延保吗？能延长多久？", "shield"),
    ("订单物流", "发货前还能改收货地址吗？", "box"),
    ("会员权益", "会员的专属客服多久能回复？", "gift"),
    ("支付方式", "支持哪些支付方式？可以货到付款吗？", "card"),
]

ICONS = {
    "return": '<path d="M4 10V5l-3 3m3-3 3 3M4 10a8 8 0 1 0 8-6"/><path d="m9 13 2 2 5-5"/>',
    "phone": '<rect x="5" y="2" width="14" height="20" rx="3"/><path d="M10 5h4m-3 14h2"/>',
    "gift": '<rect x="3" y="8" width="18" height="4" rx="1"/><path d="M5 12v9h14v-9M12 8v13m0-13C2 8 6 0 10 4q2 2 2 4Zm0 0c10 0 6-8 2-4q-2 2-2 4Z"/>',
    "receipt": '<path d="M5 3h14v18l-3-2-4 2-4-2-3 2ZM9 8h6m-6 4h6m-6 4h3"/>',
    "shield": '<path d="m12 2 8 3v6c0 5-4 9-8 11-4-2-8-6-8-11V5Zm-4 9 3 3 5-5"/>',
    "box": '<path d="M12 2 2 7v10l10 5 10-5V7zM2 7l10 5 10-5m-10 5v10M7 4.5l10 5"/>',
    "card": '<rect x="2" y="5" width="20" height="14" rx="3"/><path d="M2 10h20M6 15h3"/>',
    "plus": '<path d="M12 5v14M5 12h14"/>',
    "chat": '<path d="M20 11c0 5-4 8-9 8-1 0-2 0-3-.5L3 20l1.5-5C1 7 7 4 11 4c5 0 9 3 9 7Z"/><path d="M8 10h7m-7 4h4"/>',
    "book": '<path d="M12 6c-3-2-6-2-10-2v14c4 0 7 0 10 2 3-2 6-2 10-2V4c-4 0-7 0-10 2Zm0 0v14"/>',
    "refresh": '<path d="M20 6v5h-5M4 18v-5h5M20 11A8 8 0 0 0 6 6M4 13a8 8 0 0 0 14 5"/>',
    "arrow": '<path d="M6 18 18 6M7 6h11v11"/>',
    "check": '<circle cx="12" cy="12" r="9"/><path d="m8 12 3 3 5-6"/>',
    "document": '<path d="M6 2h8l5 5v15H5V2Zm8 0v6h5m-10 4h6m-6 4h5"/>',
    "trash": '<path d="M4 6h16m-11 0V3h6v3M6 6l1 15h10l1-15m-8 4v6m4-6v6"/>',
    "headset": '<path d="M4 13V9a8 8 0 0 1 16 0v6q0 5-6 5h-2"/><rect x="2" y="10" width="5" height="7" rx="2"/><rect x="17" y="10" width="5" height="7" rx="2"/>',
}


def icon(name, color="currentColor"):
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" width="21" height="21" fill="none" stroke="{color}" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{ICONS[name]}</svg>'


def url_svg(data):
    return "data:image/svg+xml;base64," + base64.b64encode(data.encode()).decode()


def image_tag(svg, alt=""):
    return f'<img src="{url_svg(svg)}" alt="{alt}">'


def glyph(name, color="#198872"):
    return image_tag(icon(name, color))


def esc(text):
    return html.escape(str(text))


def apply_theme():
    css = (FRONT / "style.css").read_text(encoding="utf-8")
    rules = []
    for key, name, color in [
        ("new_chat", "plus", "#0d3c36"),
        ("shuffle", "refresh", "#3a7772"),
        ("reset", "trash", "#708784"),
        ("history", "chat", "#a5ccc2"),
        ("active_chat", "chat", "#8eebcc"),
    ]:
        selector = (
            f".st-key-{key}" if key != "history" else 'div[class*="st-key-history_"]'
        )
        rules.append(
            f'{selector} button::before {{background-image:url("{url_svg(icon(name, color))}")}}'
        )
    for idx, (_, _, icon_name) in enumerate(SAMPLES):
        color, bg = [
            ("#0c886e", "#e4f6ee"),
            ("#406cb8", "#edf2fc"),
            ("#b37622", "#fff3dc"),
            ("#7960b8", "#f1edfc"),
        ][idx % 4]
        rules.append(
            f'.st-key-q{idx} button::before {{background:{bg} url("{url_svg(icon(icon_name, color))}") center / 24px no-repeat}}'
        )
    arrow = url_svg(icon("arrow", "#92a4a4"))
    rules.append(
        f'div[class*="st-key-q"] button::after {{background-image:url("{arrow}")}}'
    )
    st.html("<style>" + css + "\n".join(rules) + "</style>")


def create_chat():
    for key, chat in st.session_state.chats.items():
        if not chat["turns"]:
            st.session_state.sid = key
            return
    sid = uuid4().hex
    st.session_state.chats[sid] = {"title": "新对话", "turns": []}
    st.session_state.sid = sid


def set_chat(sid):
    st.session_state.sid = sid


def select_sample(question):
    st.session_state.pending = question


def shuffle():
    st.session_state.group = 1 - st.session_state.group


def reset_chat():
    sid = st.session_state.sid
    try:
        reply = requests.post(
            API_URL + "/api/chat/reset", json={"session_id": sid}, timeout=8
        )
        reply.raise_for_status()
    except requests.RequestException:
        st.session_state.problem = "暂时无法清空本次会话，请稍后再试。"
        return
    st.session_state.chats[sid] = {"title": "新对话", "turns": []}


def health():
    try:
        response = requests.get(API_URL + "/health", timeout=4)
        response.raise_for_status()
        return response.json()["data"]
    except (requests.RequestException, KeyError, ValueError):
        return None


def ask(question: str, sid: str):
    with requests.post(
        API_URL + "/api/chat/stream",
        json={"message": question, "session_id": sid},
        stream=True,
        timeout=(6, CODEX_TIMEOUT + 20),
    ) as response:
        response.raise_for_status()
        for line in response.iter_lines(chunk_size=1):
            if line.startswith(b"data: "):
                yield json.loads(line[6:].decode("utf-8"))


def show_sidebar(info, chat):
    with st.sidebar:
        logo = image_tag((ASSETS / "mark.svg").read_text(encoding="utf-8"))
        st.html(
            f'<div class="brand">{logo}<div>智核商城<span>ZHIHE TECH</span></div></div>'
        )
        st.button(
            "新建对话",
            key="new_chat",
            type="primary",
            width="stretch",
            on_click=create_chat,
            disabled=not chat["turns"],
        )
        st.html('<div class="side-caption">最近对话</div>')
        session = st.session_state
        with st.container(key="chat_list"):
            for i, (sid, data) in enumerate(reversed(list(session.chats.items()))):
                selected = sid == session.sid
                with st.container(key="active_chat" if selected else f"history_{i}"):
                    st.button(
                        data["title"],
                        key=f"turn_{sid}",
                        on_click=set_chat,
                        args=(sid,),
                        width="stretch",
                    )
        if info:
            items = "".join(
                f'<div class="file-item"><span>{esc(name)}</span><b>{num}</b></div>'
                for name, num in info["files"].items()
            )
            st.html(
                '<div class="kb-panel"><div class="kb-title">'
                + glyph("book", "#88e2c6")
                + "<b>商城知识库</b><i></i></div>"
                f'<div class="kb-sum">{len(info["files"])} 份资料 · {info["count"]} 条知识</div>'
                f'<div class="file-list">{items}</div></div>'
            )
            st.toggle("显示参考资料", key="show_refs", value=True)
        else:
            st.warning("后端尚未连接")


def landing():
    illustration = image_tag(
        (ASSETS / "assistant.svg").read_text(encoding="utf-8"), "小核客服"
    )
    st.html(f"""
        <div class="welcome">
          <div class="intro"><div class="eyebrow">{glyph("headset")} 智核商城服务助手</div>
           <h1>你好，我是<span>小核</span></h1>
           <p>从商品选购到售后服务，有什么可以帮你？</p>
          </div><div class="mascot">{illustration}</div>
        </div>""")
    title, more = st.columns([5, 1.45], vertical_alignment="center")
    with title:
        st.html('<h2 class="questions-label">你可以这样问</h2>')
    with more:
        st.button("换一组", key="shuffle", type="tertiary", on_click=shuffle)
    offset = st.session_state.group * 4
    for row in (0, 2):
        for index, col in enumerate(st.columns(2, gap="small")):
            idx = offset + row + index
            category, label, _ = SAMPLES[idx]
            with col:
                st.button(
                    f"**{category}**  \n{label}",
                    key=f"q{idx}",
                    width="stretch",
                    on_click=select_sample,
                    args=(label,),
                )


def show_question(question):
    st.html(f'<div class="question"><div>{esc(question)}</div></div>')


def show_answer(question, answer, sources, model, show_refs):
    safe = esc(answer)
    cited = set()

    def mark(match):
        idx = int(match.group(1))
        if not 1 <= idx <= len(sources):
            return ""
        cited.add(idx)
        return f'<sup class="cite-num">{idx}</sup>' if show_refs else ""

    text = re.sub(r"\[(\d{1,3})\]", mark, safe)
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
    model_name = esc(model) if model != "extractive" else "原文检索"
    label = "小核" if model != "extractive" else "知识库原文"
    mark_svg = image_tag((ASSETS / "mark.svg").read_text(encoding="utf-8"))
    rows = ""
    if show_refs:
        for idx, row in enumerate(sources, 1):
            if cited and idx not in cited:
                continue
            meta = row["metadata"]
            loc = f"第 {meta.get('position', '')} {meta.get('unit', '')}"
            title = esc(meta.get("file", "知识库"))
            excerpt = relevant_text(row["text"], question, answer)
            rows += f"""<details class="ref">
            <summary><span class="ref-id">{idx}</span>{glyph("document")}
            <b>{title}</b><span>{esc(loc)}</span><span class="dist">距离 {row["distance"]:.4f}</span></summary>
            <div class="excerpt">{esc(excerpt)}</div></details>"""
        if rows:
            caption = "引用资料" if cited else "检索资料"
            rows = f'<div class="references"><div class="ref-title">{caption}</div>{rows}</div>'
    st.html(f"""<div class="answer">
        <div class="agent-icon">{mark_svg}</div><div class="answer-body">
        <div class="agent-line">{label}<span>{model_name}</span></div>
        <div class="answer-text">{text}</div>{rows}
        </div></div>""")


def main():
    apply_theme()
    session = st.session_state
    if "chats" not in session:
        session.chats = {}
        session.group = 0
        create_chat()
    chat = session.chats[session.sid]
    info = health()
    show_sidebar(info, chat)
    is_chat = bool(chat["turns"])
    if info:
        mode = "RAG 知识库问答" if info["model"] != "extractive" else "知识库原文检索"
        badge = f'<span class="status">{glyph("check")}{mode}</span>'
    else:
        badge = '<span class="status offline">服务未连接</span>'
    with st.container(key="topbar"):
        left, right = st.columns([5.5, 1.4], vertical_alignment="center")
        with left:
            st.html(f'<div class="top-title">智能客服{badge}</div>')
        with right:
            if is_chat:
                st.button("清空对话", key="reset", type="tertiary", on_click=reset_chat)
    if not info:
        st.error("无法连接客服服务。请启动 FastAPI 后端，再刷新页面。")
        if st.button("重新连接"):
            st.rerun()
        return
    if "problem" in session:
        st.warning(session.pop("problem"))
    question = st.chat_input(
        "输入你的问题，按 Enter 发送", key="composer", max_chars=1000
    )
    question = (session.pop("pending", None) or question or "").strip()
    if not is_chat and not question:
        landing()
    for turn in chat["turns"]:
        show_question(turn["question"])
        show_answer(
            turn["question"],
            turn["answer"],
            turn["sources"],
            turn["model"],
            session.show_refs,
        )
    if question:
        show_question(question)
        status = st.empty()
        status.info("正在检索商城知识库…")
        answer = ""
        sources = []
        finished = False
        model = info["model"]
        try:
            with st.spinner("正在整理答复", show_time=True):
                for event in ask(question, session.sid):
                    if event["type"] == "sources":
                        sources = event["sources"]
                        model = event["model"]
                        status.info(f"已从商城知识库检索到 {len(sources)} 条相关资料。")
                    elif event["type"] == "delta":
                        answer += event["content"]
                    elif event["type"] == "done":
                        finished = True
                    elif event["type"] == "error":
                        raise RuntimeError(event["message"])
            if not finished or not answer:
                raise RuntimeError("本次连接中断，请重新发送。")
        except (requests.RequestException, ValueError, KeyError):
            status.error("客服服务暂时不可用，请检查网络和后端状态。")
        except RuntimeError as exc:
            status.error(str(exc))
        else:
            if not chat["turns"]:
                title = re.sub(r"[^\w\u4e00-\u9fff ，。？！、-]", "", question).strip()
                chat["title"] = (
                    title[:12] + ("…" if len(title) > 12 else "")
                ) or "商城咨询"
            chat["turns"].append(
                {
                    "question": question,
                    "answer": answer,
                    "sources": sources,
                    "model": model,
                }
            )
            st.rerun()
        st.button("重新发送", on_click=select_sample, args=(question,), key="retry")


if __name__ == "__main__":
    main()
