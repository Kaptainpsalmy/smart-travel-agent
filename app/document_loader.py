from langchain_community.document_loaders import PyPDFLoader
from langchain_core.documents import Document
import os
from langchain_text_splitters import RecursiveCharacterTextSplitter
from sentence_transformers import SentenceTransformer
import chromadb
from typing import List, Dict, Any
import uuid
from app.storage import VECTOR_DB_DIR


class DocumentManager:
    """
    Handles loading and managing documents for RAG.
    """
    
    def __init__(self):
        """Initialize the document manager."""
        self.documents = []
    
    def load_pdf(self, file_path: str) -> List[Document]:
        """
        Loads a single PDF file and returns its documents.
        
        Args:
            file_path: Path to the PDF file
            
        Returns:
            List of Document objects (one per page)
        """
        try:
            loader = PyPDFLoader(file_path)
            documents = loader.load()
            self.documents.extend(documents)
            return documents
        except FileNotFoundError:
            return []
        except Exception as e:
            return []
    
    def load_pdfs_from_folder(self, folder_path: str) -> List[Document]:
        """
        Loads all PDF files from a folder.
        
        Args:
            folder_path: Path to folder containing PDFs
            
        Returns:
            List of all Document objects from all PDFs
        """
        all_documents = []
        
        pdf_files = []
        for file in os.listdir(folder_path):
            if file.lower().endswith('.pdf'):
                pdf_files.append(file)
        
        for pdf_file in pdf_files:
            file_path = os.path.join(folder_path, pdf_file)
            documents = self.load_pdf(file_path)
            all_documents.extend(documents)
        return all_documents
    
    def get_stats(self) -> dict:
        """
        Returns statistics about loaded documents.
        """
        if not self.documents:
            return {"status": "No documents loaded"}
        
        sources = {}
        total_chars = 0
        
        for doc in self.documents:
            source = doc.metadata.get("source", "unknown")
            if source not in sources:
                sources[source] = 0
            sources[source] += 1
            total_chars += len(doc.page_content)
        
        return {
            "total_pages": len(self.documents),
            "total_characters": total_chars,
            "sources": sources
        }
    
    def print_stats(self):
        """Prints formatted statistics."""
        stats = self.get_stats()
        
        if stats.get("status"):
            print(stats["status"])
        else:
            print(f"Total Pages: {stats['total_pages']}")
            print(f"Total Characters: {stats['total_characters']:,}")
            print("\nPages per file:")
            for source, pages in stats['sources'].items():
                filename = source.split("/")[-1].split("\\")[-1]
                print(f"   {filename}: {pages} pages")
    
    def preview(self, num_pages: int = 3):
        """
        Shows a preview of loaded document content.
        
        Args:
            num_pages: Number of pages to preview
        """
        if not self.documents:
            print("No documents loaded to preview.")
            return
        
        for i, doc in enumerate(self.documents[:num_pages]):
            source = doc.metadata.get("source", "unknown")
            page = doc.metadata.get("page", "unknown")
            content_preview = doc.page_content[:200] + "..." if len(doc.page_content) > 200 else doc.page_content
            
            print(f"\n--- Page {page} from {source.split('/')[-1]} ---")
            print(content_preview)
        
    def chunk_documents(self, chunk_size: int = 500, chunk_overlap: int = 50) -> List[Document]:
        """
        Splits loaded documents into smaller chunks.
        
        Args:
            chunk_size: Target size of each chunk (in characters)
            chunk_overlap: Number of characters to overlap between chunks
            
        Returns:
            List of chunked Document objects
        """
        if not self.documents:
            return []
        
        # Create the splitter
        text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
            separators=["\n\n", "\n", ". ", " ", ""]  # Try these in order
        )
        
        # Split all documents
        chunks = text_splitter.split_documents(self.documents)
        
        # Store chunks
        self.chunks = chunks
        
        return chunks



    def embed_chunks(self, embedding_model_name: str = 'all-MiniLM-L6-v2'):
        """
        Creates embeddings for all chunks.
        
        Args:
            embedding_model_name: Name of the sentence-transformers model
        """
        if not hasattr(self, 'chunks') or not self.chunks:
            return
        # Initialize embedding model
        self.embedding_model = SentenceTransformer(embedding_model_name)
        
        # Extract text from each chunk
        texts = [chunk.page_content for chunk in self.chunks]
        
        # Create embeddings 
        self.embeddings = self.embedding_model.encode(texts).tolist()
        
    def store_in_vectordb(self, collection_name: str = "documents"):
        """
        Stores chunks and embeddings in ChromaDB.
        
        Args:
            collection_name: Name of the ChromaDB collection
        """
        if not hasattr(self, 'embeddings') or not self.embeddings:
            return
        self.chroma_client = chromadb.PersistentClient(path=str(VECTOR_DB_DIR))
        self.collection = self.chroma_client.get_or_create_collection(collection_name)
        
        # Prepare data for ChromaDB
        ids = [str(uuid.uuid4())[:8] for _ in self.chunks]
        texts = [chunk.page_content for chunk in self.chunks]
        metadatas = [chunk.metadata for chunk in self.chunks]

        sources = {metadata.get("source") for metadata in metadatas if metadata.get("source")}
        if sources:
            existing = self.collection.get(include=["metadatas"])
            stale_ids = []
            for existing_id, metadata in zip(existing.get("ids", []), existing.get("metadatas", [])):
                if metadata and metadata.get("source") in sources:
                    stale_ids.append(existing_id)
            if stale_ids:
                self.collection.delete(ids=stale_ids)
        
        # Add to collection
        self.collection.add(
            ids=ids,
            embeddings=self.embeddings,
            documents=texts,
            metadatas=metadatas
        )

    def load_collection(self, collection_name: str) -> bool:
        """Reconnect to an existing ChromaDB collection."""
        self.chroma_client = chromadb.PersistentClient(path=str(VECTOR_DB_DIR))
        try:
            self.collection = self.chroma_client.get_collection(collection_name)
        except Exception:
            return False

        if not hasattr(self, "embedding_model"):
            self.embedding_model = SentenceTransformer("all-MiniLM-L6-v2")

        return True


    def process_documents(self, folder_path: str = None, file_path: str = None):
        """
        Complete pipeline: Load → Chunk → Embed → Store
        
        Args:
            folder_path: Optional path to folder of PDFs
            file_path: Optional path to single PDF
        """
        # Step 1: Load
        if folder_path:
            self.load_pdfs_from_folder(folder_path)
        elif file_path:
            self.load_pdf(file_path)
        else:
            return
        
        if not self.documents:
            return
        
        # Step 2: Chunk
        self.chunk_documents()
        
        # Step 3: Embed
        self.embed_chunks()
        
        # Step 4: Store
        self.store_in_vectordb()
        
        self.print_pipeline_stats()


    def search_documents(self, query: str, k: int = 3) -> List[Dict[str, Any]]:
        """
        Searches the vector database for relevant chunks.
        
        Args:
            query: User's question
            k: Number of results to return
            
        Returns:
            List of relevant chunks with metadata and similarity scores
        """
        if not hasattr(self, 'collection'):
            return []
        
        # Create query embedding
        query_embedding = self.embedding_model.encode(query).tolist()
        
        # Search
        results = self.collection.query(
            query_embeddings=[query_embedding],
            n_results=k,
            include=["documents", "metadatas", "distances"]
        )
        
        # Format results
        formatted_results = []
        if results['ids'][0]:
            for i in range(len(results['ids'][0])):
                distance = results['distances'][0][i]
                similarity = 1 / (1 + distance)
                
                formatted_results.append({
                    "content": results['documents'][0][i],
                    "metadata": results['metadatas'][0][i],
                    "similarity": round(similarity, 3)
                })
        
        return formatted_results
    

    def print_pipeline_stats(self):
        """Prints statistics about the processing pipeline."""
        print(f"   Original pages: {len(self.documents)}")
        print(f"   Created chunks: {len(self.chunks)}")
        print(f"   Embeddings created: {len(self.embeddings)}")
        if hasattr(self, 'collection'):
            print(f"   Stored in collection: {self.collection.name}")


    def _format_context(self, search_results: List[Dict[str, Any]]) -> str:
        """
        Formats search results into a context string for the LLM.
        
        Args:
            search_results: Results from search_documents()
            
        Returns:
            Formatted context string with source information
        """
        if not search_results:
            return "No relevant documents found."
        
        context_parts = []
        
        for i, result in enumerate(search_results, 1):
            source = result['metadata'].get('source', 'unknown')
            page = result['metadata'].get('page', 'unknown')
            similarity = result['similarity']
            content = result['content']
            
            # Format each chunk with its source
            chunk_text = f"[Document {i}] Source: {source}, Page: {page}\n{content}"
            context_parts.append(chunk_text)
        
        return "\n\n---\n\n".join(context_parts)
    

    def ask_question(self, query: str, llm, k: int = 3) -> Dict[str, Any]:
        """
        Full RAG query: Search → Format → LLM → Answer
        
        Args:
            query: User's question
            llm: LangChain LLM instance (from your config.py)
            k: Number of chunks to retrieve
            
        Returns:
            Dictionary with answer and source information
        """
        # Step 1: Search for relevant chunks
        search_results = self.search_documents(query, k=k)
        
        if not search_results:
            return {
                "answer": "I couldn't find any relevant information in the documents.",
                "sources": []
            }
        
        # Step 2: Format context
        context = self._format_context(search_results)
        
        # Step 3: Create the prompt
        prompt = f"""You are a helpful assistant that answers questions based ONLY on the provided context.
If the answer cannot be found in the context, say "I don't find that information in the provided documents."
Do not use any prior knowledge or make up information.

CONTEXT:
{context}

QUESTION: {query}

ANSWER (based only on the context above):"""
        
        # Step 4: Send to LLM
        from langchain_core.messages import HumanMessage
        response = llm.invoke([HumanMessage(content=prompt)])
        answer = response.content
        
        # Step 5: Format sources for transparency
        sources = []
        for result in search_results:
            sources.append({
                "source": result['metadata'].get('source', 'unknown'),
                "page": result['metadata'].get('page', 'unknown'),
                "similarity": result['similarity']
            })
        
        return {
            "answer": answer,
            "sources": sources,
            "context_used": context[:500] + "..." if len(context) > 500 else context
        }
    



    def ask_with_citations(self, query: str, llm, k: int = 3) -> str:
        """
        Asks a question and returns answer with source citations.
        
        Args:
            query: User's question
            llm: LangChain LLM instance
            k: Number of chunks to retrieve
            
        Returns:
            Formatted answer with citations
        """
        result = self.ask_question(query, llm, k)
        
        answer = result['answer']
        sources = result['sources']
        
        # Add source citations
        if sources:
            answer += "\n\nSources:"
            for i, source in enumerate(sources, 1):
                filename = source['source'].split('/')[-1].split('\\')[-1]
                answer += f"\n   {i}. {filename} (page {source['page']})"
        
        return answer



    def show_chunks_and_embeddings(self, num_chunks: int = 5):
        """
        Displays chunks and their corresponding embeddings.
        
        Args:
            num_chunks: Number of chunks to display
        """
        if not hasattr(self, 'chunks') or not self.chunks:
            return
        
        if not hasattr(self, 'embeddings') or not self.embeddings:
            return
        
        for i in range(min(num_chunks, len(self.chunks))):
            chunk = self.chunks[i]
            embedding = self.embeddings[i]
            
            source = chunk.metadata.get('source', 'unknown')
            page = chunk.metadata.get('page', 'unknown')
            content_preview = chunk.page_content[:150] + "..." if len(chunk.page_content) > 150 else chunk.page_content
            
            print(f"\nCHUNK {i+1}")
            print(f"   Source: {source.split('/')[-1].split('\\')[-1]}")
            print(f"   Page: {page}")
            print(f"   Characters: {len(chunk.page_content)}")
            print(f"   Content: {content_preview}")
            print(f"\n   EMBEDDING (first 10 of {len(embedding)} dimensions):")
            print(f"   [{', '.join([f'{x:.4f}' for x in embedding[:10]])} ...]")
            print("-"*70)


    def compare_embeddings(self, query: str, num_chunks: int = 3):
        """
        Shows similarity scores between query and chunks.
        
        Args:
            query: Search query
            num_chunks: Number of top chunks to show
        """
        from numpy import dot
        from numpy.linalg import norm
        
        if not hasattr(self, 'embeddings') or not self.embeddings:
            return
        
        # Create query embedding
        query_embedding = self.embedding_model.encode(query)
        
        # Calculate similarity with all chunks
        similarities = []
        for i, emb in enumerate(self.embeddings):
            # Cosine similarity
            similarity = dot(query_embedding, emb) / (norm(query_embedding) * norm(emb))
            similarities.append((i, similarity))
        
        # Sort by similarity (highest first)
        similarities.sort(key=lambda x: x[1], reverse=True)
        
        # Show top matches
        for rank, (idx, score) in enumerate(similarities[:num_chunks], 1):
            chunk = self.chunks[idx]
            source = chunk.metadata.get('source', 'unknown')
            content_preview = chunk.page_content[:100] + "..." if len(chunk.page_content) > 100 else chunk.page_content
            
            print(f"\nRANK {rank} - Similarity: {score:.4f}")
            print(f"   Source: {source.split('/')[-1].split('\\')[-1]}")
            print(f"   Content: {content_preview}")
