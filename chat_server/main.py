import json
import uvicorn

from pathlib import Path
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver
from agent import build_agent
from database import init_db, save_messages, get_thread_messages

from tooling.catelog import build_tool_registry 
from routes.tools import router as tools_router
from routes.chats import router as chat_router
from routes.threads import router as thread_router


BASE_DIR = Path(__file__).resolve().parent
CHECKPOINT_DB_PATH = BASE_DIR / "checkpoints.db"

@asynccontextmanager
async def lifespan(app: FastAPI):

    await init_db()

    async with AsyncSqliteSaver.from_conn_string(
        str(CHECKPOINT_DB_PATH)
    )as checkpointer:
        
        await checkpointer.setup()

        tool_registry = build_tool_registry()

        app.state.tool_registry = tool_registry
        app.state.checkpointer = checkpointer
        app.state.agent_factory = build_agent

        app.state.agent = build_agent(
            checkpointer,
            tool_registry.get_enabled_tools()    
        )

        yield

        

app = FastAPI(lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins =["*"],
    allow_methods =["*"],
    allow_headers = ["*"]
)

class Response(BaseModel):
    message : str
    thread_id : str

app.include_router(tools_router)
app.include_router(chat_router)
app.include_router(thread_router)

if __name__ == "__main__":

    uvicorn.run(
        "main:app",
        host = "127.0.0.1",
        port = 8000,
        reload=True
    )