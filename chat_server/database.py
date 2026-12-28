from pathlib import Path
import aiosqlite
import json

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
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            thread_id TEXT NOT NULL,
            role TEXT NOT NULL,
            content TEXT NOT NULL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,

            FOREIGN KEY (thread_id)
                REFERENCES threads(thread_id)
                ON DELETE CASCADE
        );

        CREATE INDEX IF NOT EXISTS idx_messages_thread_id
        ON messages(thread_id);

        CREATE TABLE IF NOT EXISTS tool_executions(
            id INTEGER PRIMARY KEY AUTOINCREMENT,

            assistant_message_id INTEGER NOT NULL,

            tool_call_id TEXT NOT NULL,
            tool_name TEXT NOT NULL,
            arguments TEXT NOT NULL,

            status TEXT NOT NULL DEFAULT 'running',

            output TEXT,
            error TEXT,

            started_at TEXT DEFAULT CURRENT_TIMESTAMP,
            completed_at TEXT,

            FOREIGN KEY (assistant_message_id)
                REFERENCES messages(id)
                ON DELETE CASCADE,
            UNIQUE(assistant_message_id, tool_call_id)
        );

        CREATE INDEX IF NOT EXISTS idx_tool_execution_message_id
        ON tool_executions(assistant_message_id);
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

        messages = await cursor.fetchall()
        result = []

        for message in messages:
            message = dict(message)

            tool_cursor = await db.execute("""
                SELECT
                    tool_call_id,
                    tool_name,
                    arguments,
                    status,
                    output,
                    error,
                    started_at,
                    completed_at
                FROM tool_executions
                WHERE assistant_message_id = ?
                ORDER BY id ASC
            """, (message["id"],))

            tool_rows = await tool_cursor.fetchall()
            tool_events = []

            for tool in tool_rows:
                tool = dict(tool)

                tool["arguments"] = json.loads(tool["arguments"])

                tool_events.append({
                    "tool_call_id": tool["tool_call_id"],
                    "tool_name": tool["tool_name"],
                    "args": tool["arguments"],
                    "status": tool["status"],
                    "output": tool["output"],
                    "error": tool["error"],
                    "started_at": tool["started_at"],
                    "completed_at": tool["completed_at"],
                })

                message["toolEvents"] = tool_events

            result.append(message)

    return result    


async def create_assistant_message(thread_id: str) -> int:
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("PRAGMA foreign_keys = ON")

        cursor = await db.execute("""
            INSERT INTO messages(thread_id, role, content)
            VALUES (?, ?, ?)
        """, (thread_id, "assistant", ""))

        message_id = cursor.lastrowid

        await db.commit()

        return message_id

async def update_assistant_message(
        message_id: int,
        content: str
):
    async with aiosqlite.connect(DB_PATH) as db:

        await db.execute("""
            UPDATE messages
            SET content = ?
            WHERE id = ?
        """, (content, message_id))

        await db.commit()

async def save_tool_execution_start(
        assistant_message_id: int,
        tool_call_id: str,
        tool_name: str,
        arguments: dict
):

    async with aiosqlite.connect(DB_PATH) as db:

        await db.execute("""
            INSERT INTO tool_executions(
                assistant_message_id,
                tool_call_id,
                tool_name,
                arguments,
                status
            )
            VALUES (?, ?, ?, ?, 'running')
        """,(
            assistant_message_id,
            tool_call_id,
            tool_name,
            json.dumps(arguments)
        ))

        await db.commit()


async def save_tool_execution_end(
        tool_call_id: str,
        output: str
):
    async with aiosqlite.connect(DB_PATH) as db:

        await db.execute("""
            UPDATE tool_executions
                SET
                status = 'completed',
                output = ?,
                completed_at = CURRENT_TIMESTAMP
            WHERE tool_call_id = ?
        """, (str(output), tool_call_id))

        await db.commit()

async def save_tool_execution_error(
        tool_call_id: str,
        error:str
):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            UPDATE tool_executions
            SET
                status = 'error',
                error = ?,
                completed_at = CURRENT_TIMESTAMP
                WHERE tool_call_id = ?
            """, (error, tool_call_id)) 

        await db.commit()

async def get_threads():
    async with aiosqlite.connect(DB_PATH) as db:
        thread_cursor = await db.execute("""
            SELECT thread_id, title 
            FROM threads 
        """)

        threads = []
        thread_rows = await thread_cursor.fetchall()
        for row in thread_rows:

            thread = {}
            thread["name"] = row[1]
            thread["id"] = row[0]

            threads.append(thread)

    return threads

