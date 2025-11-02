import aiosqlite
import asyncio
from collections import defaultdict

DB = "saathi.db"

async def compute():
    async with aiosqlite.connect(DB) as db:
        cur = await db.execute("SELECT user_id, text, intent, timestamp FROM interactions ORDER BY timestamp DESC")
        rows = await cur.fetchall()
    by_user = defaultdict(list)
    for u,t,i,ts in rows:
        by_user[u].append((t,i,ts))
    flags = []
    for user, items in by_user.items():
        texts = [t for t,i,ts in items if i=="query_memory" or i=="other"]
        freq = {}
        for tt in texts:
            freq[tt] = freq.get(tt,0)+1
        repeats = sum(1 for v in freq.values() if v>=3)
        if repeats >= 1:
            flags.append({"user":user, "reason":"repeated queries", "evidence_count":repeats})
    print("Flags:", flags)

if __name__ == "__main__":
    asyncio.run(compute())
