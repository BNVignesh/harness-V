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


# @app.post("/chat")
# async def chat(request: Response):
#     config = {"configurable": {"thread_id": request.thread_id}}
#     #print(request)
#     await save_messages(request.thread_id, "user", request.message)

#     async def generate():

#         assistent_parts = []    

#         try:
#             async for chunk, metadata in app.state.agent.astream(
                
#                 {
#                     "messages":[ {
#                         "role": "user",
#                         "content": request.message
#                     }]
#                 },
#                 config = config,
#                 stream_mode="messages"
#             ):
                
#                 if metadata.get("langgraph_node") != 'model':
#                     continue

#                 content = chunk.content
#                 token_text = ""
#                 print(content)

#                 if isinstance(content, str):
#                     token_text = content
#                 elif isinstance(content, list):
#                     token_text = "".join(
#                         block["text"]
#                         for block in content
#                         if isinstance(block, dict)
#                         and isinstance(block.get("text"), str)
#                     )


#                 if token_text:
#                     assistent_parts.append(token_text)
#                     yield(
#                         f"data: {json.dumps({
#                             'type' : 'token',
#                             'content': token_text
#                         })}\n\n"
#                     )

#             assistent_reponse = "".join(assistent_parts)

#             if(assistent_reponse):
#                 await save_messages(
#                     request.thread_id,
#                     "assistant",
#                     assistent_reponse
#                 )

                
#             yield f"data: {json.dumps({'type': 'done'})}\n\n"

#         except Exception as e:
#             yield f"data: {json.dumps({'type' : 'error', 'content': str(e)})} \n\n"

#     return StreamingResponse(
#         generate(),
#         media_type= "text/event-stream",
#         headers = {
#             "Cache-Control": "no-cache",
#             "X-Accel-Buffering": "no"
#         }
#     )



# @app.get("/threads/{thread_id}/messages")
# async def read_thread_messages(thread_id: str):
    
#     messages = await get_thread_messages(thread_id)

#     return (
#         {
#             "thread_id": thread_id,
#             "messages": messages
#         }
#     )

if __name__ == "__main__":

    uvicorn.run(
        "main:app",
        host = "127.0.0.1",
        port = 8000,
        reload=True
    )