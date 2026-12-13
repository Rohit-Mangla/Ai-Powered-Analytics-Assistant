from pathlib import Path
from langchain_community.document_loaders import PyPDFLoader, TextLoader, Docx2txtLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_chroma import Chroma
from langchain_groq import ChatGroq
from langchain_core.prompts import ChatPromptTemplate
from app.config import settings

def ask_document(path: str, question: str):
    ext = Path(path).suffix.lower()
    loader = PyPDFLoader(path) if ext == ".pdf" else TextLoader(path, encoding="utf-8") if ext == ".txt" else Docx2txtLoader(path)
    docs = loader.load()
    chunks = RecursiveCharacterTextSplitter(chunk_size=900, chunk_overlap=150).split_documents(docs)
    embeddings = HuggingFaceEmbeddings(model_name="sentence-transformers/all-MiniLM-L6-v2")
    store = Chroma.from_documents(chunks, embeddings)
    docs = store.as_retriever(search_kwargs={"k": 4}).invoke(question)
    context = "\n\n".join(d.page_content for d in docs)
    if not settings.groq_api_key:
        return {"answer": "Set GROQ_API_KEY to generate an answer. Retrieved document excerpts are included as sources.",
                "sources": [d.page_content[:400] for d in docs]}
    llm = ChatGroq(api_key=settings.groq_api_key, model=settings.groq_model, temperature=0)
    prompt = ChatPromptTemplate.from_messages([
        ("system", "Answer only from the supplied document context. If unsupported, say so. Context:\n{context}"),
        ("human", "{question}")])
    answer = (prompt | llm).invoke({"context": context, "question": question}).content
    return {"answer": answer, "sources": [d.metadata for d in docs]}
