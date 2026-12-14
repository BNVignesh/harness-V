from langchain_core.tools import BaseTool

class ToolRegistry:

    def __init__(self):
        self._tools: dict[str, BaseTool]= {}
        self._enabled: set[str] = set()

    def register(self, tool: BaseTool, enabled: bool = True):

        name = tool.name

        if name in self._tools:
            raise ValueError("The tool is already registered")

        self._tools[name] = tool

        if enabled:
            self._enabled.add(name)


    def get(self, name: str)-> BaseTool | None:

        return self._tools.get(name) 

    def enable(self, name: str):

        if name not in self._tools:
            raise ValueError(f"unknown tool {name}")

        self._enabled.add(name)

    def disable(self, name: str):
        if name not in self._tools:
            raise ValueError(f"Unknown tool {name}")

        self._enabled.discard(name)

    def get_enabled_tools(self)-> list[BaseTool]:

       return [
            tool
            for name, tool in self._tools.items()
              if name in self._enabled
        ]

    def list_tools(self)->list[dict]:

        return [
            {
                "name": tool.name,
                "description": tool.description,
                "args": tool.args,
                "enabled": name in self._enabled
            }

            for name, tool in self._tools.items()
        ]

    