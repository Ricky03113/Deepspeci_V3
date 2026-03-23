import os
import hashlib
from langchain_community.vectorstores import FAISS
from langchain_ollama import OllamaEmbeddings
from config.settings import VECTOR_STORE_PATH
from config.model_config import OLLAMA_MODEL


def _text_hash(text: str) -> str:
    """SHA-256 hex digest of the input text (first 16 chars for brevity)."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


class VectorDBWrapper:
    def __init__(self, index_name="deepspeci_docs", persist=True):
        self.index_name = index_name
        self.embeddings = OllamaEmbeddings(model=OLLAMA_MODEL)
        self.persist = persist
        self.vector_db = None
        self._content_hash: str | None = None
        if persist:
            self.store_path = os.path.join(VECTOR_STORE_PATH, self.index_name)
            os.makedirs(self.store_path, exist_ok=True)
            self._initialize_store()

    def _initialize_store(self):
        index_file = os.path.join(self.store_path, "index.faiss")
        if os.path.exists(index_file):
            self.vector_db = FAISS.load_local(self.store_path, self.embeddings, allow_dangerous_deserialization=True)
        else:
            self.vector_db = FAISS.from_texts(["Initialization stub"], self.embeddings)
            self.vector_db.save_local(self.store_path)

    def add_texts(self, texts, metadatas=None, content_hash: str = None):
        """Add texts to the vector store.
        
        If *content_hash* matches the previously stored hash, the call
        is a no-op (cache hit) and embedding is skipped entirely.
        """
        if content_hash and content_hash == self._content_hash and self.vector_db is not None:
            print("   FAISS cache hit — skipping re-embedding.")
            return
        if self.vector_db is None:
            # In-memory mode: create fresh index from the provided texts
            self.vector_db = FAISS.from_texts(texts, self.embeddings, metadatas=metadatas)
        else:
            self.vector_db.add_texts(texts, metadatas=metadatas)
        self._content_hash = content_hash
        if self.persist:
            self.vector_db.save_local(self.store_path)

    def search(self, query: str, k: int = 3):
        if self.vector_db is None:
            return []
        return self.vector_db.similarity_search(query, k=k)

    def clear(self):
        """Drop the in-memory index so the next ``add_texts`` starts fresh."""
        self.vector_db = None
        self._content_hash = None
