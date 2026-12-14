from tooling.catelog import build_tool_registry
registry = build_tool_registry()

# List all registered tools
print("REGISTERED TOOLS")

for tool in registry.list_tools():
    print(tool["name"], tool["enabled"])


# Disable calculator
registry.disable("calculator")

print("\nENABLED TOOLS")

for tool in registry.get_enabled_tools():
    print(tool.name)


# Enable calculator again
registry.enable("calculator")

print("\nAFTER ENABLING CALCULATOR")

for tool in registry.get_enabled_tools():
    print(tool.name)


# Direct tool invocation
calculator = registry.get("calculator")

result = calculator.invoke({
    "a": 10,
    "b": 20,
    "operation": "add"
})

print("\nCALCULATOR RESULT:", result)