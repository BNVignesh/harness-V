import json

from fastapi import APIRouter, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from database import(
    save_messages,
    save_tool_execution_end,
    save_tool_execution_error,
    save_tool_execution_start,
    create_assistant_message,
    update_assistant_message
) 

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
    assitant_message_id = await create_assistant_message(
        request.thread_id
    )

    async def generate():
        assistant_parts = []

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
                    event_type = app_event["type"]

                    if event_type == "token":
                        assistant_parts.append(app_event["content"])
                    elif event_type == "tool_start":
                        await save_tool_execution_start(
                            assistant_message_id= assitant_message_id,
                            tool_call_id=app_event["tool_call_id"],
                            tool_name= app_event["tool_name"],
                            arguments=app_event["args"]
                        )
                    elif event_type == "tool_end":
                        await save_tool_execution_end(
                            tool_call_id=app_event["tool_call_id"],
                            output=app_event["output"]
                        )

                    elif event_type == "tool_error":
                        await save_tool_execution_error(
                            tool_call_id=app_event["tool_call_id"],
                            error=app_event["error"]
                        )

                    yield f"data: {json.dumps(app_event)}\n\n"

            assistant_response = "".join(assistant_parts)
            await update_assistant_message(
                message_id=assitant_message_id,
                content=assistant_response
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