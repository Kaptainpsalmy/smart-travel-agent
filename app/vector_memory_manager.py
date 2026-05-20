import chromadb
from sentence_transformers import SentenceTransformer
from typing import List, Dict, Any, Optional
import uuid
from datetime import datetime
from app.storage import VECTOR_DB_DIR, sanitize_token

class VectorMemoryManager:
    """
    Manages semantic memory using ChromaDB vector database.
    Stores conversation memories and retrieves them by meaning.
    """
    
    def __init__(self, user_id: str = "default_user"):
        """Sets up vector memory for a specific user."""
        self.user_id = sanitize_token(user_id, default="traveler")
        
        # Initialize ChromaDB client
        self.client = chromadb.PersistentClient(path=str(VECTOR_DB_DIR))
        
        # Get or create collection for this user
        self.collection_name = f"memories_{user_id}"
        
        try:
            self.collection = self.client.get_collection(self.collection_name)
        except Exception:
            self.collection = self.client.create_collection(self.collection_name)
        
        # Initialize embedding model (free, local)
        self.embedding_model = SentenceTransformer('all-MiniLM-L6-v2')
    
    def add_memory(self, text: str, metadata: Dict[str, Any]) -> str:
        """Stores a memory in the vector database."""
        memory_id = str(uuid.uuid4())[:8]
        
        metadata["timestamp"] = datetime.now().isoformat()
        metadata["user_id"] = self.user_id
        
        embedding = self.embedding_model.encode(text).tolist()
        
        self.collection.add(
            ids=[memory_id],
            embeddings=[embedding],
            documents=[text],
            metadatas=[metadata]
        )
        
        return memory_id
    
    def search_memories(self, query: str, limit: int = 3) -> List[Dict[str, Any]]:
        """Searches for memories similar to the query."""
        query_embedding = self.embedding_model.encode(query).tolist()
        
        results = self.collection.query(
            query_embeddings=[query_embedding],
            n_results=limit,
            include=["documents", "metadatas", "distances"]
        )
        
        memories = []
        if results['ids'][0]:
            for i in range(len(results['ids'][0])):
                distance = results['distances'][0][i]
                similarity = 1 / (1 + distance)
                
                memory = {
                    "id": results['ids'][0][i],
                    "text": results['documents'][0][i],
                    "metadata": results['metadatas'][0][i],
                    "similarity": round(similarity, 3)
                }
                memories.append(memory)
        
        return memories
    
    def find_booking_by_reference(self, booking_ref: str) -> Optional[Dict[str, Any]]:
        """
        Searches stored memories for a specific booking reference.

        Args:
            booking_ref: Booking reference to find
            
        Returns:
            Summary containing that booking, or None
        """
        for memory in self.get_all_memories():
            metadata = memory.get("metadata", {})
            if metadata.get("booking_reference") == booking_ref:
                return memory
        return None

    
    def get_relevant_context(self, query: str, similarity_threshold: float = 0.5) -> str:
        """Gets memories relevant to the user's query."""
        memories = self.search_memories(query, limit=3)
        
        relevant = []
        for mem in memories:
            if mem['similarity'] >= similarity_threshold:
                relevant.append(f"- {mem['text']} (Ref: {mem['metadata'].get('booking_reference', 'N/A')})")
        
        if relevant:
            return "RELEVANT MEMORIES:\n" + "\n".join(relevant)
        else:
            return "No relevant memories found."
    
    def get_all_memories(self) -> List[Dict[str, Any]]:
        """Returns all stored memories for this user."""
        results = self.collection.get(include=["documents", "metadatas"])
        
        memories = []
        if results['ids']:
            for i in range(len(results['ids'])):
                memory = {
                    "id": results['ids'][i],
                    "text": results['documents'][i],
                    "metadata": results['metadatas'][i]
                }
                memories.append(memory)
        
        return memories
