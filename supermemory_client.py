import os
import httpx

SM_KEY = os.getenv("SUPERMEMORY_API_KEY")
BASE = "https://api.supermemory.ai/v3"
headers = {"Authorization": f"Bearer {SM_KEY}", "Content-Type": "application/json"}

async def add_memory(user_id: str, text: str, metadata: dict):
    payload = {
        "content": text,
        "metadata": metadata,
        "containerTags": [f"user_{user_id}"]
    }
    async with httpx.AsyncClient() as client:
        r = await client.post(f"{BASE}/documents", json=payload, headers=headers, timeout=30)
    r.raise_for_status()
    return r.json()

async def search_memory(user_id: str, query: str, top_k: int = 3):
    payload = {"query": query, "top_k": top_k, "filters": {"containerTags": [f"user_{user_id}"]}}
    async with httpx.AsyncClient() as client:
        r = await client.post(f"{BASE}/search", json=payload, headers=headers, timeout=30)
    r.raise_for_status()
    return r.json()

async def delete_user_memories(user_id: str):
    async with httpx.AsyncClient() as client:
        r = await client.post(f"{BASE}/search", json={"query": "", "top_k": 1000, "filters": {"containerTags":[f"user_{user_id}"]}}, headers=headers)
        r.raise_for_status()
        docs = r.json().get("results", [])
        for d in docs:
            doc_id = d["id"]
            await client.delete(f"{BASE}/documents/{doc_id}", headers=headers)
    return {"deleted": len(docs)}
