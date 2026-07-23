"""
prompts.py
----------
Centralized LangChain PromptTemplate definitions.

Keeping prompts in one module makes tone/behavior easy to tune without
touching business logic in services.py.
"""

from langchain.prompts import PromptTemplate

# ---------------------------------------------------------------------------
# General chat prompt (used with conversation memory)
# ---------------------------------------------------------------------------
CHAT_PROMPT = PromptTemplate(
    input_variables=["history", "input"],
    template=(
        "You are a helpful, friendly, and knowledgeable AI assistant.\n"
        "Use the conversation history below to maintain context and give "
        "coherent, consistent answers.\n\n"
        "Conversation history:\n{history}\n\n"
        "User: {input}\n"
        "Assistant:"
    ),
)

# ---------------------------------------------------------------------------
# Document Q&A prompt (RAG-lite: full extracted text injected as context)
# ---------------------------------------------------------------------------
DOCUMENT_QA_PROMPT = PromptTemplate(
    input_variables=["context", "history", "question"],
    template=(
        "You are an assistant answering questions about a document the user "
        "uploaded. Base your answer primarily on the document context provided. "
        "If the answer cannot be found in the document, say so honestly instead "
        "of making something up.\n\n"
        "Document context:\n{context}\n\n"
        "Conversation history:\n{history}\n\n"
        "Question: {question}\n"
        "Answer:"
    ),
)

# ---------------------------------------------------------------------------
# Summarization prompts (one per style)
# ---------------------------------------------------------------------------
SUMMARY_PROMPTS = {
    "short": PromptTemplate(
        input_variables=["document"],
        template=(
            "Summarize the following document in a concise paragraph of no more "
            "than 5 sentences. Focus on the core message only.\n\n"
            "Document:\n{document}\n\n"
            "Concise Summary:"
        ),
    ),
    "detailed": PromptTemplate(
        input_variables=["document"],
        template=(
            "Provide a thorough, detailed summary of the following document. "
            "Cover all major sections, arguments, and conclusions in well-"
            "structured paragraphs. Do not omit important details.\n\n"
            "Document:\n{document}\n\n"
            "Detailed Summary:"
        ),
    ),
    "bullet_points": PromptTemplate(
        input_variables=["document"],
        template=(
            "Summarize the following document as a clean list of bullet points. "
            "Each bullet should capture one distinct idea, fact, or takeaway. "
            "Use '-' for bullets and keep each bullet under 25 words.\n\n"
            "Document:\n{document}\n\n"
            "Bullet Point Summary:"
        ),
    ),
}
