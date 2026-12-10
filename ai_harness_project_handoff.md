# AI Harness Project --- Conversation Handoff

*Last updated: 10 December 2026*

This document captures the project context, implementation decisions,
current architecture, known issues, and roadmap discussed in the ChatGPT
conversation. It is intended to be uploaded or pasted into a future
ChatGPT conversation so work can continue without reconstructing the
history.

------------------------------------------------------------------------

## 1. Project overview

The project is a personal **AI harness**: an application that wraps an
LLM/agent with the infrastructure needed to manage conversations, tools,
memory, execution, observability, and eventually evaluation.

The current implementation uses:

-   **Frontend:** React, initialized with Vite.
-   **Backend:** Python FastAPI.
-   **Agent framework:** LangChain `create_agent` and LangGraph.
-   **Model:** Google Gemini through `ChatGoogleGenerativeAI`.
-   **Agent state/checkpointing:** LangGraph SQLite checkpointer
    (`AsyncSqliteSaver`).
-   **Application persistence:** SQLite through `aiosqlite`.
-   **Transport:** Server-Sent Events (SSE) streamed from a FastAPI
    `POST /chat` endpoint and consumed with the browser Fetch streaming
    API.

The user wants to understand how the harness works internally and build
it incrementally, rather than copy a large implementation without
understanding it. Explain concepts and code step by step, use the actual
current architecture, and avoid unnecessary rewrites.

## 2. Phase 0 status

**Phase 0 is complete:** a basic persistent chat interface connected to
a persistent agent backend.

Implemented capabilities:

1.  React chat interface.
2.  FastAPI backend.
3.  Streaming assistant text from backend to frontend.
4.  LangChain agent with at least one tool.
5.  LangGraph thread-based checkpointing.
6.  Persistent LangGraph state using SQLite rather than in-memory
    checkpointing.
7.  Separate application SQLite database storing threads and messages.
8.  API endpoint to retrieve messages for a thread.
9.  Frontend loads existing messages when the component mounts.
10. Frontend persists the active thread ID in `localStorage`, so a page
    refresh reopens the same conversation.

The user has not yet implemented the later harness features such as rich
tool-execution events, a tool registry, long-term user memory, model
management, traces, approvals, or evaluation.

------------------------------------------------------------------------

## 3. Repository layout

The intended project layout is approximately:

``` text
ai-harness/
├── backend/
│   ├── main.py
│   ├── agent.py
│   ├── database.py
│   ├── app.db
│   ├── checkpoints.db
│   ├── .env
│   └── requirements.txt
│
└── frontend/
    ├── src/
    │   ├── components/
    │   │   └── ChatWindow.jsx
    │   ├── App.jsx
    │   ├── App.css
    │   └── main.jsx
    ├── package.json
    └── index.html
```

The actual backend directory observed in logs was:

``` text
/mnt/data/python/harness/chat_server/
```

The user's Python environment is a virtual environment under that
project and the Python version in the traceback was Python 3.14.

### Frontend initialization

The React app was initialized as a separate sibling project using Vite:

``` bash
npm create vite@latest frontend -- --template react
cd frontend
npm install
npm run dev
```

Frontend dev URL: `http://localhost:5173`

Backend dev URL: `http://127.0.0.1:8000`

Run the backend with:

``` bash
uvicorn main:app --reload
```

If launching with `python main.py`, the file can include:

``` python
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host="127.0.0.1",
        port=8000,
        reload=True
    )
```

During development, the separate Uvicorn command is preferred.

------------------------------------------------------------------------

## 4. Agent implementation

The original agent was built with LangChain's `create_agent`, Gemini, a
simple tool, and `InMemorySaver`.

The agent configuration included:

``` python
from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain.agents.middleware import SummarizationMiddleware

load_dotenv()

def get_user_info():
    """Get user information."""
    return "No user profile"

llm = ChatGoogleGenerativeAI(
    model="gemini-3.5-flash-lite"
)

def build_agent(checkpointer):
    return create_agent(
        model=llm,
        tools=[get_user_info],
        system_prompt="You are a helpful AI assistant.",
        middleware=[
            SummarizationMiddleware(
                model=llm,
                trigger=("tokens", 1000),
                keep=("messages", 2)
            )
        ],
        checkpointer=checkpointer,
    )
```

Important points:

-   The agent factory `build_agent(checkpointer)` is used so FastAPI can
    initialize the checkpointer during application startup and pass it
    into the agent.
-   The user originally used `InMemorySaver`; it was replaced with a
    persistent SQLite checkpointer.
-   `thread_id` is passed through LangGraph config:

``` python
config = {
    "configurable": {
        "thread_id": thread_id
    }
}
```

-   The same thread ID must be reused for the same conversation.
    Different thread IDs represent separate LangGraph conversation
    state.
-   The summarization middleware may summarize older context when its
    configured trigger is reached. The complete original message history
    is therefore also stored separately in the application database.

### SQLite checkpointer

Package installed:

``` bash
pip install langgraph-checkpoint-sqlite
```

Async checkpointer import:

``` python
from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver
```

The checkpointer is opened in FastAPI lifespan:

``` python
async with AsyncSqliteSaver.from_conn_string(
    str(CHECKPOINT_DB_PATH)
) as checkpointer:
    await checkpointer.setup()
    app.state.agent = build_agent(checkpointer)
    yield
```

Keep this connection alive for the application's lifetime. Do not
instantiate and close it for every request.

The checkpointer database is `checkpoints.db`.

------------------------------------------------------------------------

## 5. Application database

The application database is separate from LangGraph's checkpoint
database.

Purpose:

-   Store the complete user-facing conversation history.
-   Retrieve messages after page reload.
-   Later query message history for analytics and charts.
-   Eventually support conversation lists, search, export, etc.

The application database is SQLite, accessed asynchronously using
`aiosqlite`.

Install:

``` bash
pip install aiosqlite
```

### Current schema

Two tables were created:

``` sql
CREATE TABLE IF NOT EXISTS threads (
    thread_id TEXT PRIMARY KEY,
    title TEXT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS messages (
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
```

A `users` table has deliberately not been added yet because
authentication/user identity has not been implemented. At present, a
thread ID identifies a conversation, but it does not authenticate or
establish ownership.

### `database.py` responsibilities

The current module has:

-   `DB_PATH`
-   `init_db()`
-   `save_messages(thread_id, role, content)`
-   `get_thread_messages(thread_id)`

A corrected reference implementation:

``` python
from pathlib import Path
import aiosqlite

DB_PATH = Path(__file__).resolve().parent / "app.db"


async def init_db():
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("PRAGMA foreign_keys = ON")

        await db.executescript("""
            CREATE TABLE IF NOT EXISTS threads (
                thread_id TEXT PRIMARY KEY,
                title TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS messages (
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
        """)

        await db.commit()


async def save_messages(thread_id: str, role: str, content: str):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("PRAGMA foreign_keys = ON")

        await db.execute("""
            INSERT OR IGNORE INTO threads(thread_id, title)
            VALUES (?, ?)
        """, (
            thread_id,
            content[:60] if role == "user" else "New Conversation"
        ))

        await db.execute("""
            INSERT INTO messages(thread_id, role, content)
            VALUES (?, ?, ?)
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
```

### Important debugging lessons encountered

1.  `aiosqlite.Connection.executescript()` does not accept parameter
    bindings. Use `execute()` for parameterized SQL.
2.  In Python, `(thread_id)` is just a string in parentheses, not a
    tuple. Use `(thread_id,)` for one SQL parameter.
3.  A typo in `PRAGMA foreign_keys` such as `foreigh_keys` is not valid.
    SQLite foreign key enforcement is connection-specific, so enable it
    on connections that need it.
4.  `updated_at` should be updated when a message is added; do not
    update `created_at`.
5.  Avoid four opening quotes in a triple-quoted SQL string (`""""`);
    use exactly `"""`.
6.  SQL values must use `?` placeholders rather than string
    interpolation.
7.  `executescript()` is suitable for schema setup; use `execute()` for
    individual parameterized statements.

The user encountered and fixed all of these issues.

------------------------------------------------------------------------

## 6. FastAPI backend

### Current responsibilities

-   Initialize application database at startup.
-   Open SQLite LangGraph checkpointer at startup.
-   Build the agent with that checkpointer.
-   Receive a user message and thread ID.
-   Persist user message.
-   Invoke the agent using the thread ID.
-   Stream model text as SSE events.
-   Persist completed assistant response.
-   Expose a GET endpoint to retrieve thread messages.

### Main application lifecycle

The main module uses FastAPI lifespan:

``` python
@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()

    async with AsyncSqliteSaver.from_conn_string(
        str(CHECKPOINT_DB_PATH)
    ) as checkpointer:
        await checkpointer.setup()
        app.state.agent = build_agent(checkpointer)
        yield

app = FastAPI(lifespan=lifespan)
```

The checkpointer remains open while the server runs.

### Request model

Prefer naming the request model `ChatRequest` rather than `Response`:

``` python
class ChatRequest(BaseModel):
    message: str
    thread_id: str
```

### Chat endpoint behavior

The current endpoint is:

``` text
POST /chat
```

Expected JSON body:

``` json
{
  "message": "Hello",
  "thread_id": "some-stable-thread-id"
}
```

The endpoint saves the user message first, then calls:

``` python
app.state.agent.astream(
    {
        "messages": [
            {
                "role": "user",
                "content": request.message
            }
        ]
    },
    config=config,
    stream_mode="messages"
)
```

It filters chunks by metadata:

``` python
if metadata.get("langgraph_node") != "model":
    continue
```

This metadata filter should be checked if the app stops showing model
text. The actual node metadata can be inspected rather than assuming the
name.

For each chunk, `chunk.content` can be a string or a list of content
blocks. Text is extracted and sent to React as an SSE token event.

The assistant response is accumulated in `assistant_parts` and should be
saved **once, after the async stream loop completes**, not inside the
loop. The `done` event must also be emitted once after the loop.

### SSE format

SSE event framing uses:

``` text
data: {"type":"token","content":"Hello"}
```

That means each event ends with two actual newline characters (`\n\n`).

A helper can make this safer:

``` python
def sse(data: dict) -> str:
    return f"data: {json.dumps(data)}\n\n"
```

Examples:

``` python
yield sse({"type": "token", "content": token_text})
yield sse({"type": "done"})
yield sse({"type": "error", "content": str(e)})
```

### History endpoint

The backend exposes:

``` text
GET /threads/{thread_id}/messages
```

Implementation:

``` python
@app.get("/threads/{thread_id}/messages")
async def read_thread_messages(thread_id: str):
    messages = await get_thread_messages(thread_id)
    return {
        "thread_id": thread_id,
        "messages": messages
    }
```

### CORS

For local Vite development, a suitable configuration is:

``` python
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_methods=["*"],
    allow_headers=["*"]
)
```

The user has also used `allow_origins=["*"]` during development. If
credentials/cookies are introduced, use explicit origins rather than
wildcard origins.

------------------------------------------------------------------------

## 7. React frontend

### Current responsibilities

-   Maintain chat message state.
-   Maintain loading state.
-   Maintain input state.
-   Generate/retrieve stable thread ID.
-   POST user messages to FastAPI.
-   Read the SSE response using `fetch()` and `ReadableStream`.
-   Append streamed tokens to the existing assistant message.
-   GET old messages on mount and restore the chat after reload.

### Important SDK distinction

The user initially asked about using the LangChain React SDK /
`useStream`.

The distinction explained:

-   `useStream` from `@langchain/react` is designed primarily for
    LangGraph Server streaming protocol.
-   The current backend is a custom FastAPI `/chat` endpoint with a
    custom SSE protocol.
-   It is not automatically compatible with `useStream`.
-   Current recommendation: keep the custom Fetch streaming client for
    now. Later either adapt the backend to LangGraph Server protocol or
    implement a compatible adapter if adopting `useStream` is still
    desired.

### Stable thread ID

The thread ID should persist through page reloads. Current frontend
pattern:

``` jsx
const [thread_id] = useState(() => {
    let id = localStorage.getItem("thread_id");

    if (!id) {
        id = crypto.randomUUID();
        localStorage.setItem("thread_id", id);
    }

    return id;
});
```

This is a single active thread per browser for now. A future thread
sidebar will require selecting and switching IDs rather than relying on
one localStorage key.

### Restore messages on component mount

Import:

``` jsx
import { useState, useEffect } from "react";
```

Use:

``` jsx
useEffect(() => {
    async function loadMessages() {
        try {
            const response = await fetch(
                `${API_URL}/threads/${thread_id}/messages`
            );

            if (!response.ok) {
                throw new Error("Failed to load messages");
            }

            const data = await response.json();

            setMessages(data.messages.map((msg) => ({
                role: msg.role === "assistant" ? "AI" : msg.role,
                content: msg.content
            })));
        } catch (error) {
            console.error("Error loading messages:", error);
        }
    }

    loadMessages();
}, [thread_id]);
```

A history loading state is recommended so the user does not send a new
message before prior history has loaded.

### Correct message state updates

When a user sends a message, append a user message and an empty
assistant message:

``` jsx
setMessages((prev) => [
    ...prev,
    { role: "user", content: message },
    { role: "AI", content: "" }
]);
```

When a token arrives, update the existing last assistant message:

``` jsx
setMessages((prev) => {
    const updated = [...prev];
    const lastMessage = updated[updated.length - 1];

    updated[updated.length - 1] = {
        ...lastMessage,
        content: lastMessage.content + data.content
    };

    return updated;
});
```

Important explanation already covered with the user:

-   `...lastMessage` copies the object's properties; it does not append
    an object.
-   The explicit `content` property overrides the copied `content`.
-   `lastMessage.content + data.content` accumulates streamed chunks.
-   Replacing content with only `data.content` would lose previous
    chunks.

### React arrow function pitfalls encountered

1.  This does not return an array:

``` jsx
setMessages((prev) => {
    [...prev, newMessage]
});
```

It must explicitly return, or use parentheses for implicit return:

``` jsx
setMessages((prev) => [
    ...prev,
    newMessage
]);
```

2.  This `map()` does not return JSX:

``` jsx
messages.map((msg) => {
    <div>{msg.content}</div>
})
```

Use implicit return:

``` jsx
messages.map((msg, index) => (
    <div key={index}>{msg.content}</div>
))
```

3.  `console.log(messages)` immediately after `setMessages()` reads the
    state from the current render, not the newly scheduled state. To
    inspect state changes, use:

``` jsx
useEffect(() => {
    console.log("Messages updated:", messages);
}, [messages]);
```

4.  `TextDecoder` must be called with `.decode()`:

``` javascript
buffer += decoder.decode(value, { stream: true });
```

5.  SSE separator must be actual newline characters:

``` javascript
const events = buffer.split("\n\n");
```

not `"/n/n"`.

6.  The submit button should use:

``` jsx
disabled={loading || !input.trim()}
```

7.  Set loading true before starting the fetch and false in `finally`:

``` javascript
setLoading(true);
...
finally {
    setLoading(false);
}
```

8.  The component must export itself, not the browser's `window` object:

``` javascript
export default ChatWindow;
```

------------------------------------------------------------------------

## 8. Current architecture and data flow

There are two SQLite databases, each with a distinct responsibility.

``` text
                     React frontend
                           |
             +-------------+-------------+
             |                           |
       POST /chat               GET /threads/{id}/messages
             |                           |
             +-------------+-------------+
                           |
                       FastAPI
                           |
              +------------+------------+
              |                         |
       Application DB               LangGraph Agent
          app.db                          |
              |                      Checkpointer
       threads table                       |
       messages table                checkpoints.db
              |                         |
       Conversation history         Agent state/context
       Analytics queries            Thread continuation
```

The user-facing history and LangGraph checkpoint state are separate:

-   `app.db` holds complete stored user/assistant messages for display
    and querying.
-   `checkpoints.db` holds LangGraph graph state/checkpoints for agent
    continuation.
-   Summarization middleware can compress older context sent to the
    model. Full history remains separately available in the application
    database.

------------------------------------------------------------------------

## 9. Phase 1: Next implementation --- tool execution observability

The latest agreed next step is **tool execution observability**.

Reason:

-   The current agent already has a tool, `get_user_info`.
-   The FastAPI endpoint currently filters to model node messages:

``` python
if metadata.get("langgraph_node") != "model":
    continue
```

-   This hides tool execution from the frontend.
-   A harness should expose the agent's execution process, not just its
    final text response.

### Desired user experience

When the user asks something that requires a tool, the UI should show a
sequence such as:

1.  Model decides to call a tool.
2.  Tool starts executing.
3.  Tool result is returned.
4.  Model generates final answer.

Illustrative UI flow:

``` text
MODEL
Decides to call get_user_info

TOOL EXECUTION
get_user_info() — Running

TOOL RESULT
"No user profile"

MODEL
Generates final response
```

### Proposed structured SSE event protocol

Extend custom SSE events beyond just `token`, `done`, and `error`.

  Event type     Purpose
  -------------- ----------------------------
  `token`        Model-generated text chunk
  `tool_start`   Tool execution started
  `tool_end`     Tool execution completed
  `tool_error`   Tool execution failed
  `done`         Agent execution finished
  `error`        Agent execution failed

Illustrative payloads:

``` json
{
  "type": "tool_start",
  "tool": "get_user_info"
}
```

``` json
{
  "type": "tool_end",
  "tool": "get_user_info",
  "result": "No user profile"
}
```

These are proposed app-level events, not necessarily the exact native
LangGraph stream event format. Before coding, inspect the actual
LangGraph streaming metadata/chunk types available in the installed
versions. Understand which stream modes expose model messages, tool
calls, tool results, and state updates. Then translate those into the
app's own stable SSE event protocol.

### Database extension

Current database stores user and assistant text messages. Consider
extending it to store tool execution records, either as:

-   Tool-call/tool-result message roles, or
-   A dedicated `tool_executions` table.

A dedicated table may eventually be more useful for observability:

-   execution ID
-   thread ID
-   tool name
-   input (JSON)
-   output (JSON/text)
-   status
-   start time
-   end time
-   error details

Do not implement this prematurely without first understanding the native
LangGraph event stream.

### React extension

Add UI components for:

-   Tool execution card.
-   Running/completed/failed status.
-   Tool name.
-   Optional tool input/result display.
-   Timeline/order of execution events.

Keep the current chat text streaming behavior intact.

### Suggested next teaching sequence

The next conversation should begin by explaining **LangGraph streaming
modes and how tool calls/results appear in the stream**, using the
user's current `agent.astream(..., stream_mode="messages")` code. Then
inspect the installed API/version if needed and build a minimal
tool-event experiment before changing the main backend.

------------------------------------------------------------------------

## 10. Overall harness roadmap

After tool execution observability, the planned roadmap is:

### Phase 1 --- Tool execution observability

-   Inspect LangGraph streaming modes/events.
-   Emit structured tool start/end/error SSE events.
-   Persist tool execution history.
-   Render tool execution in React.

### Phase 2 --- Tool registry and execution management

-   Multiple tools.
-   Tool registry/metadata.
-   Tool schemas and descriptions.
-   Tool execution status and error handling.
-   Permission boundaries.

### Phase 3 --- Context and memory management

-   Short-term thread memory.
-   Long-term user memory across threads.
-   Context window management.
-   Summarization.
-   Retrieval of relevant prior information.
-   Explicit distinction between full message history and model context.

### Phase 4 --- Model management

-   Multiple model providers/models.
-   Model selection/configuration.
-   Model routing.
-   Retry and fallback strategies.
-   Per-model settings.

### Phase 5 --- Tracing and monitoring

-   Model execution time.
-   Token consumption.
-   Tool execution duration.
-   Errors and execution traces.
-   Per-thread run inspection.
-   Analytics dashboard.

### Phase 6 --- Safety and execution control

-   Human approval for sensitive tool calls.
-   Tool permissions.
-   Execution limits.
-   Timeouts and cancellation.
-   Safe handling of untrusted tool output.

### Phase 7 --- Evaluation and testing

-   Test agent responses.
-   Evaluate tool selection.
-   Compare model performance.
-   Detect regressions.
-   Build repeatable test datasets and evaluation workflows.

### Eventual UI sections

The eventual developer-facing application could have:

-   Chat
-   Threads
-   Tools
-   Models
-   Memory
-   Traces
-   Analytics
-   Evaluation

This is a longer-term target, not a list of features already
implemented.

------------------------------------------------------------------------

## 11. Important design principles agreed so far

1.  **Build incrementally.** Implement one capability at a time and
    verify it before moving on.
2.  **Understand internals.** Explain why LangGraph/FastAPI/React code
    works, rather than only providing code.
3.  **Keep frontend and backend separate.**
4.  **Separate application history from agent checkpoint state.**
5.  **Use stable thread IDs.** A thread ID must remain the same for a
    conversation across requests and page reloads.
6.  **Save complete conversation history separately from summarized
    model context.**
7.  **Stream structured events.** The frontend should eventually
    understand model text, tool lifecycle, errors, and completion
    separately.
8.  **Persist completed assistant messages once.** Do not write a
    partial assistant message to the messages table after every token.
9.  **Do not send `done` for every token.** Emit it once after the agent
    stream finishes.
10. **Do not assume stream metadata.** Inspect actual event metadata and
    chunk content for the installed LangGraph version.
11. **Do not treat localStorage thread IDs as authentication.** When
    user accounts are introduced, validate thread ownership on the
    backend.
12. **Keep the custom SSE protocol explicit and stable.** The React
    frontend currently uses `fetch()` streaming, not the LangGraph React
    `useStream` protocol.

------------------------------------------------------------------------

## 12. Known caveats / future fixes

-   Current thread ID in localStorage represents one active conversation
    per browser. A proper conversation sidebar and thread switching are
    still pending.
-   No authentication or user ownership checks yet.
-   Current application DB has no `users` table.
-   Current app stores assistant response only after successful
    completion. If the agent fails mid-response, the user message
    remains but the assistant partial response may not be persisted.
    Later add message/run statuses such as `pending`, `completed`, and
    `failed`.
-   Tool execution events are not yet exposed in the frontend.
-   The current endpoint filters `langgraph_node == "model"`; this must
    be revisited when exposing tool execution.
-   Current app uses a custom SSE protocol. It is not directly
    compatible with LangGraph's `useStream` hook without adapting to the
    LangGraph Server protocol or writing a compatible adapter.
-   For production, avoid `allow_origins=["*"]` if credentials are used;
    configure exact origins.
-   Consider handling client disconnects and cancellation so an agent
    run does not continue unnecessarily after the user disconnects.
-   Consider concurrency and SQLite connection behavior if multiple
    simultaneous requests target the same thread.
-   Keep SQLite files out of source control if they contain user
    conversations or secrets; use appropriate backup and privacy
    practices.
-   Do not expose sensitive tool inputs/results to the frontend without
    considering permissions and data redaction.

------------------------------------------------------------------------

## 13. How a future ChatGPT conversation should continue

When this file is supplied in a new conversation, treat it as the
authoritative project handoff.

The user has completed Phase 0 and wants to proceed with Phase 1.

**Start here:**

1.  Acknowledge the current project state briefly.
2.  Continue with LangGraph streaming internals.
3.  Explain how to observe model/tool events using the installed
    LangGraph version.
4.  Use a small isolated experiment to inspect actual streamed chunks
    and metadata.
5.  Then update the FastAPI SSE generator to emit `tool_start`,
    `tool_end`, `tool_error`, `token`, `done`, and `error` events.
6.  Extend persistence for tool executions.
7.  Update React to render tool execution status and results.

Do not restart the project from scratch, replace SQLite without a
reason, or jump ahead to long-term memory/model routing before the
tool-observability phase is understood and working.

------------------------------------------------------------------------

## 14. Current project status summary

  Area                                Status
  ----------------------------------- -----------------
  Vite React frontend                 Implemented
  FastAPI backend                     Implemented
  LangChain agent                     Implemented
  Gemini model integration            Implemented
  Basic tool (`get_user_info`)        Implemented
  Token streaming over custom SSE     Implemented
  LangGraph in-memory checkpointing   Replaced
  SQLite LangGraph checkpointer       Implemented
  Application SQLite database         Implemented
  Thread/message schema               Implemented
  Save user/assistant messages        Implemented
  Retrieve thread messages            Implemented
  Restore chat on page reload         Implemented
  Stable thread ID in localStorage    Implemented
  Multi-thread sidebar/switching      Not implemented
  Authentication/user ownership       Not implemented
  Tool execution event streaming      Next
  Tool execution persistence          Planned
  Tool execution UI                   Planned
  Long-term memory                    Planned
  Model management/routing            Planned
  Tracing/monitoring dashboard        Planned
  Human approval/safety controls      Planned
  Evaluation framework                Planned

**Phase 0: Complete. Next: Phase 1 --- Tool execution observability.**
