from sentence_transformers import SentenceTransformer
from PIL import Image
import os

class EmbeddingService:
    _instance = None
    _text_model = None
    _image_model = None

    def __new__(cls):
        if cls._instance is None:
            print("Initializing EmbeddingService (loading models)...")
            cls._instance = super(EmbeddingService, cls).__new__(cls)
            
            # 1. Load Text Model (MiniLM - 384 dimensions) - For Chat & Documents
            cls._text_model = SentenceTransformer('all-MiniLM-L6-v2')
            
            # 2. Load Image Model (CLIP - 512 dimensions) - For Images
            cls._image_model = SentenceTransformer('clip-ViT-B-32')
            
            print("Embedding models (text & image) loaded.")
        return cls._instance

    def create_text_embedding(self, text: str) -> list[float]:
        """Standard text embedding for chat history and documents."""
        if not text:
            return []
        # Encode purely as text
        return self._text_model.encode(text).tolist()

    def create_image_embedding(self, image_path: str) -> list[float]:
        """Visual embedding: 'See' the image content."""
        try:
            img = Image.open(image_path)
            # Encode the pixel data
            return self._image_model.encode(img).tolist()
        except Exception as e:
            print(f"Error creating image embedding: {e}")
            return []

    def create_clip_text_embedding(self, text: str) -> list[float]:
        """
        CRITICAL FIX: Creates a text embedding compatible with the Image Index.
        Use this ONLY when searching the image database.
        """
        if not text:
            return []
        # Use the IMAGE model (CLIP) to encode the text query
        return self._image_model.encode(text).tolist()

embedding_service = EmbeddingService()