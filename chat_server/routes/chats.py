import json

from fastapi import APIRouter, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from database import save_messages
from .stream_event import process_langgraph_events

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
        assitant_parts = []

        try:
            async for event in http_request.app.state.agent.astream({
                "messages":[
                    {
                        "role":"user",
                        "content": request.message
                    }
                ]
            }, config = config, stream_mode = ['messages', 'updates'], version = 'v2'):

                app_events = process_langgraph_events(event)

                for app_event in app_events:

                    if app_event['type'] == 'token':
                        assitant_parts.append(app_event['content'])

                    yield(f"data: {json.dumps(app_event)}\n\n")

            assistant_response = "".join(assitant_parts)
            if assistant_response:
                await save_messages(
                    request.thread_id,
                    "assistant",
                    assistant_response
                )

            yield f"data: {json.dumps({'type': 'done'})}\n\n"

        except Exception as e :
            print(f"Chat Streaming error : {e}")

            yield(
                f"data: {json.dumps({
                    'type': 'error',
                    'content': "an error occured whild processing your message"
                })}\n\n"
            )

    return StreamingResponse(
        generate(), 
        media_type= "text/event-stream",
        headers = {
            "cache-control": "no-cache",
            "x-Accel-Buffering": "no",
        }   
    )

