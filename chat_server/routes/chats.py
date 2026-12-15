import json

from fastapi import APIRouter, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from database import save_messages

router = APIRouter(
    prefix= "/chat",
    tags= ["Chat"]
)

class ChatRequest(BaseModel):
    message: str
    thread_id: str

@router.post("/")
async def chat(request: ChatRequest, http_request: Request):

    config = {"configurable":{
        "thread_id": request.thread_id
    }}

    await save_messages(request.thread_id, "user", request.message)

    async def generate():
        assitent_parts = []

        try:
            async for chunk, metadata in http_request.app.state.agent.astream({
                "messages":[
                    {
                        "role":"user",
                        "content": request.message
                    }
                ]
            }, config = config, stream_mode = "messages"):

                if metadata.get("langgraph_node") != "model":
                    continue

                content = chunk.content

                token_text = ""

                if isinstance(content, str):
                    token_text = content

                if isinstance(content, list):
                    token_text = "".join(
                        block["text"]

                        for block in content
                        if isinstance(block, dict) and isinstance(block.get('text'), str)
                    )

                if token_text:
                    assitent_parts.append(token_text)

                    yield(
                        f"data: {json.dumps({
                            'type': 'token',
                            'content': token_text
                        })}\n\n"
                    )
            assistent_response = "".join(assitent_parts)

            if assistent_response:
                await save_messages(
                    request.thread_id,
                    "assistent",
                    assistent_response
                )

            yield f"data: {json.dumps({'type': 'done'})}\n\n"

        except Exception as e :
            yield f"data: {json.dumps({
                'type': 'error',
                'content': str(e)
            })}\n\n"

    return StreamingResponse(
        generate(), 
        media_type= "text/event-stream",
        headers = {
            "cache-control": "no-cache",
            "x-Accel-Buffering": "no",
        }   
    )

