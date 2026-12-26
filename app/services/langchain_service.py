"""LangChain 负责构造多轮提示、调用模型和解析文本。"""

from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.runnables import RunnableLambda

from app.prompts.system_prompts import RAG_SYSTEM_PROMPT
from app.services.llm.codex_chat import CodexChat


class LangChainChatService:
    def __init__(self, llm: CodexChat):
        self.llm = llm
        prompt = ChatPromptTemplate.from_messages(
            [
                ("system", RAG_SYSTEM_PROMPT),
                MessagesPlaceholder("history"),
                ("human", "{question}"),
            ]
        )
        self.chain = prompt | RunnableLambda(llm.generate) | StrOutputParser()

    def answer(self, question: str, history: list, sources: list[dict]) -> str:
        context = "\n\n".join(
            f"[{i}] {row['metadata'].get('file', '知识库')}\n{row['text']}"
            for i, row in enumerate(sources, 1)
        )
        return self.chain.invoke(
            {"context": context, "history": history, "question": question}
        )
