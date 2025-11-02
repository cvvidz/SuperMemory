import aiosqlite
DB_PATH = "saathi.db"

async def init_db():
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
        CREATE TABLE IF NOT EXISTS interactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id TEXT,
            direction TEXT,
            text TEXT,
            intent TEXT,
            memory_doc_id TEXT,
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
        )""")
        await db.commit()

async def log_interaction(user_id, direction, text, intent=None, memory_doc_id=None):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("INSERT INTO interactions (user_id,direction,text,intent,memory_doc_id) VALUES (?,?,?,?,?)",
                         (user_id,direction,text,intent,memory_doc_id))
        await db.commit()
