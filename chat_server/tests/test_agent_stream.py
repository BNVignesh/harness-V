
import asyncio
from pathlib import Path
from pprint import pprint

from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver

from agent import build_agent
from tooling.catelog import build_tool_registry
from routes.stream_event import process_langgraph_events


BASE_DIR = Path(__file__).resolve().parent.parent
CHECKPOINT_DB_PATH = BASE_DIR / "phase1_test_checkpoints.db"


async def main():
    registry = build_tool_registry()
    tools = registry.get_enabled_tools()

    async with AsyncSqliteSaver.from_conn_string(
        str(CHECKPOINT_DB_PATH)
    ) as checkpointer:

        await checkpointer.setup()

        agent = build_agent(checkpointer, tools)

        config = {
            "configurable": {
                "thread_id": "phase1-stream-test"
            }
        }

        async for event in agent.astream(
            {
                "messages": [
                    {
                        "role": "user",
                        "content": (
                            "Use the calculator tool to calculate "
                            "125 multiplied by 8. Show the result."
                        )
                    }
                ]
            },
            config=config,
            stream_mode=["messages", "updates"],
            version="v2"
        ):

            # print("\n" + "=" * 60)
            # print("EVENT TYPE:", event["type"])
            # print("=" * 60)

            # if event["type"] == "messages":
            #     message, metadata = event["data"]

            #     print("NODE:", metadata.get("langgraph_node"))
            #     print("MESSAGE CLASS:", type(message).__name__)
            #     print("CONTENT:")
            #     pprint(message.content)

            #     print("TOOL CALLS:")
            #     pprint(getattr(message, "tool_calls", None))

            #     print("TOOL CALL CHUNKS:")
            #     pprint(getattr(message, "tool_call_chunks", None))

            # elif event["type"] == "updates":
            #     print("GRAPH UPDATE:")
            #     pprint(event["data"])


            print("\nLANGGRAPH_EVENT:")
            pprint(event)

            app_events = process_langgraph_events(event)

            print("\nAPPLICATOIN EVENTS:")

            for app_event in app_events:
                pprint(app_event)


if __name__ == "__main__":
    asyncio.run(main())