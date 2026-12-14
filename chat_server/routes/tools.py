from fastapi import APIRouter, Request, HTTPException

router = APIRouter(
    prefix= "/tools",
    tags = ["Tools"]
)

@router.get("/")

async def get_tools(request: Request):

    registry = request.app.state.tool_registry

    return {
        "tools": registry.list_tools()
    }

@router.get("/{tool_name}")
async def get_tool(toolname:str, request: Request):

    registry = request.app.state.tool_registry

    tool = registry.get(toolname)

    if tool is None:
        raise HTTPException(
            status_code= 404,
            detail = "Tool not found"
        )

    return {
        "name": tool.name,
        "description": tool.description,
        "args": tool.args
    }

@router.post("/{tool_name}/enable")
async def enable_tool(tool_name: str, request: Request):
    registry = request.app.status.tool_registry

    try:
        registry.enable(tool_name)

        request.app.state.agent = request.app.state.agent_factory(
            request.app.state.checkpointer,
            registry.get_enabled_tools()
        )

        return {
            "message": f"{tool_name} enabled",
            "tools": registry.list_tools()
        }
    except ValueError as e:
        raise HTTPException(status_code= 404, detail= str(e))


@router.post("/{tool_name}/disable")
async def disable_tool(tool_name: str, request: Request):
    registry = request.app.state.tool_registry()

    try:
        registry.disable(tool_name)
        request.app.state.agent = request.app.state.agent_factory(
            request.app.state.checkpointer,
            registry.get_tool_list()
        )

        return {
            "messages": "{tool_name} disabled",
            "tools": registry.get_enabled_tools()
        }

    except ValueError as e:
        raise HTTPException(status_code= 404, detail= str(e))

    