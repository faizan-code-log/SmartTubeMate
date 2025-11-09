import re
from app.modules.models.llm_model import LLMModelManager
from langchain_core.prompts import ChatPromptTemplate


def sanitize_filename(title: str) -> str:
    sanitized_title = re.sub(r"[^a-zA-Z0-9_]", "", title)
    sanitized_title = sanitized_title.replace(" ", "")
    sanitized_title = sanitized_title.strip()[:255]
    return sanitized_title


def get_llm_response(query: str) -> str:
    llm_model_manager = LLMModelManager()
    llm = llm_model_manager.get_model()
    prompt = ChatPromptTemplate.from_messages(
        [
            (
                "system",
                "You are a helpful assistant that takes a query and give the two words keywords for a Chat Text Label.",
            ),
            ("human", "{query}"),
        ]
    )

    chain = prompt | llm
    response = chain.invoke({"query": query})
    return response.content
