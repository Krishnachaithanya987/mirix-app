import faiss
import numpy as np
import os
from app.services.embedding_service import embedding_service

# --- Text Index (MiniLM) ---
TEXT_DIMENSION = 384 
TEXT_INDEX_FILE = "mirix_text_index.faiss"

# --- Image Index (CLIP) ---
IMAGE_DIMENSION = 512
IMAGE_INDEX_FILE = "mirix_image_index.faiss"

class VectorDBService:
    _instance = None
    _text_index = None
    _image_index = None

    def __new__(cls):
        if cls._instance is None:
            print("Initializing VectorDBService...")
            cls._instance = super(VectorDBService, cls).__new__(cls)
            
            # Initialize indices
            cls._text_index = faiss.IndexIDMap(faiss.IndexFlatL2(TEXT_DIMENSION))
            cls.load_text_index()
            
            cls._image_index = faiss.IndexIDMap(faiss.IndexFlatL2(IMAGE_DIMENSION))
            cls.load_image_index()
            
            print("VectorDBService initialized.")
        return cls._instance

    # --- Text Functions ---
    def add_text_embedding(self, embedding: list[float], chunk_id: int):
        if not embedding: return
        try:
            vector = np.array([embedding]).astype('float32')
            chunk_id_np = np.array([chunk_id], dtype=np.int64)
            self._text_index.add_with_ids(vector, chunk_id_np)
        except Exception as e:
            print(f"Error adding text embedding: {e}")

    def search_similar_text(self, query_text: str, k: int = 5) -> list[int]:
        query_vector = embedding_service.create_text_embedding(query_text)
        if not query_vector: return []
        
        query_vector_np = np.array([query_vector]).astype('float32')
        try:
            D, I = self._text_index.search(query_vector_np, k)
            return [int(id) for id in I[0] if id != -1]
        except Exception as e:
            print(f"Error searching text index: {e}")
            return []

    # --- Image Functions ---
    def add_image_embedding(self, embedding: list[float], chunk_id: int):
        if not embedding: return
        try:
            vector = np.array([embedding]).astype('float32')
            chunk_id_np = np.array([chunk_id], dtype=np.int64)
            self._image_index.add_with_ids(vector, chunk_id_np)
        except Exception as e:
            print(f"Error adding image embedding: {e}")

    def search_similar_images(self, query_text: str, k: int = 3) -> list[int]:
        # --- CRITICAL FIX: Use CLIP text embedding ---
        # This matches the query dimension (512) to the image dimension (512)
        query_vector = embedding_service.create_clip_text_embedding(query_text)
        if not query_vector: return []

        query_vector_np = np.array([query_vector]).astype('float32')
        try:
            D, I = self._image_index.search(query_vector_np, k)
            return [int(id) for id in I[0] if id != -1]
        except Exception as e:
            print(f"Error searching image index: {e}")
            return []

    def save_indices(self):
        try:
            faiss.write_index(self._text_index, TEXT_INDEX_FILE)
            faiss.write_index(self._image_index, IMAGE_INDEX_FILE)
            print("FAISS indices saved.")
        except Exception as e:
            print(f"Error saving indices: {e}")

    @staticmethod
    def load_text_index():
        if os.path.exists(TEXT_INDEX_FILE):
            try:
                cls = VectorDBService
                cls._text_index = faiss.read_index(TEXT_INDEX_FILE)
            except Exception as e:
                print(f"Error loading text index: {e}")

    @staticmethod
    def load_image_index():
        if os.path.exists(IMAGE_INDEX_FILE):
            try:
                cls = VectorDBService
                cls._image_index = faiss.read_index(IMAGE_INDEX_FILE)
            except Exception as e:
                print(f"Error loading image index: {e}")

vector_db_service = VectorDBService()