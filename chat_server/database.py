from pathlib import Path
import aiosqlite

DB_PATH = Path(__file__).resolve().parent / "app.db"

async def init_db():
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("PRAGMA foreign_keys = ON")

        await db.executescript("""
            CREATE TABLE IF NOT EXISTS threads(
                thread_id TEXT PRIMARY KEY,
                title TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS messages(
                id  INTEGER PRIMARY KEY AUTOINCREMENT,
                thread_id TEXT NOT NULL,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,

                FOREIGN KEY (thread_id)
                    REFERENCES threads(thread_id)
                    ON DELETE CASCADE
            );

            CREATE INDEX IF NOT EXISTS idx_messages_thread_id
            ON messages(thread_id)
        """)

        await db.commit()


async def save_messages(thread_id: str, role: str, content: str):

    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("PRAGMA foreign_keys = ON")
        
        await db.execute("""
            INSERT OR IGNORE INTO threads(thread_id, title) VALUES (?, ?)
        """, (thread_id, content[:60] if role == "user" else "New Conversation"))

        await db.execute("""
            INSERT INTO messages(thread_id, role, content) VALUES(?, ?, ?)
        """, (thread_id, role, content))

        await db.execute("""
            UPDATE threads 
            SET updated_at = CURRENT_TIMESTAMP
            WHERE thread_id = ? 
        """, (thread_id,))

        await db.commit()


async def get_thread_messages(thread_id: str):

    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row

        cursor = await db.execute("""
            SELECT id, thread_id, role, content, created_at
            FROM messages
            WHERE thread_id = ? 
            ORDER BY id ASC
        """, (thread_id,))

        rows = await cursor.fetchall()

        return [dict(row) for row in rows]



