import os
from langchain_community.vectorstores import FAISS
from langchain_community.embeddings import OllamaEmbeddings
from config.settings import VECTOR_STORE_PATH

class VectorDBWrapper:
    def __init__(self, index_name="deepspeci_docs"):
        self.index_name = index_name
        self.embeddings = OllamaEmbeddings(model="llama3:8b")
        self.store_path = os.path.join(VECTOR_STORE_PATH, self.index_name)
        os.makedirs(self.store_path, exist_ok=True)
        self.vector_db = None
        self._initialize_store()

    def _initialize_store(self):
        index_file = os.path.join(self.store_path, "index.faiss")
        if os.path.exists(index_file):
            self.vector_db = FAISS.load_local(self.store_path, self.embeddings, allow_dangerous_deserialization=True)
        else:
            # Create an empty vector store initialized with a stub doc to preserve format
            self.vector_db = FAISS.from_texts(["Initialization stub"], self.embeddings)
            self.vector_db.save_local(self.store_path)

    def add_texts(self, texts, metadatas=None):
        self.vector_db.add_texts(texts, metadatas=metadatas)
        self.vector_db.save_local(self.store_path)

    def search(self, query: str, k: int = 4):
        return self.vector_db.similarity_search(query, k=k)
