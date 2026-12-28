from fastapi import APIRouter, Request

from database import get_thread_messages, get_threads

router = APIRouter(
    prefix = "/threads",
    tags = ["Threads"]
)

@router.get("/")
async def get_all_thread_names():
    threads = await get_threads()
    return threads

@router.get("/{thread_id}/messages")
async def read_thread_messages(thread_id: str):
    messages = await get_thread_messages(thread_id)

    return {
        "thread_id": thread_id,
        "messages": messages
    }
