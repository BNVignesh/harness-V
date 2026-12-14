from tooling.registry import ToolRegistry

from tooling.implementations.calculator import calculator
from tooling.implementations.datetime_tool import get_datetime
from tooling.implementations.text_analyzer import text_analyzer


def build_tool_registry():
    registry = ToolRegistry()

    registry.register(calculator)
    registry.register(get_datetime)
    registry.register(text_analyzer)

    return registry
    