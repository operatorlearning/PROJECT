"""Quick integration smoke test for RAG pipeline."""
import asyncio, sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.core.rag.embeddings import get_embedding_service, _embedding_service
from app.core.rag.vector_store import FaissVectorStore, get_vector_store
import numpy as np


async def main():
    svc = get_embedding_service()
    print(f"use_openai={svc._use_openai}, dim={svc._dim}")

    texts = [
        "RAG 是检索增强生成技术，结合了检索和生成两种能力。",
        "FAISS 是 Meta 开发的向量相似度搜索库。",
        "Python asyncio 用于异步编程。",
    ]

    vecs = await svc.embed_texts(texts)
    print(f"Embedding shape: {vecs.shape}, dtype={vecs.dtype}")

    # Test vector store
    store = FaissVectorStore("__test__")
    meta = [{"text": t, "doc_id": "d1", "doc_title": "test", "source": "test", "chunk_index": i}
            for i, t in enumerate(texts)]
    store.add_vectors(vecs, meta, start_id=0)
    print(f"Vector store total: {store.total}")

    # Search
    query_vec = await svc.embed_query("FAISS 向量搜索")
    print(f"Query vec shape: {query_vec.shape}")
    results = store.search(query_vec, top_k=2)
    for score, m in results:
        print(f"  [{score:.4f}] {m['text'][:50]}")

    # Cleanup
    store.clear()
    import shutil
    test_dir = os.path.join("data", "vector_store", "__test__")
    if os.path.exists(test_dir):
        shutil.rmtree(test_dir)
    print("Test passed!")


if __name__ == "__main__":
    asyncio.run(main())
