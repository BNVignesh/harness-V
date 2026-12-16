from langchain_core.messages import AIMessage,  AIMessageChunk, ToolMessage

def extract_text(content)->str:
    """
    Extract readable text from LangChain message content.
    Supports both string and list-based content.
    """
    if isinstance(content, str):
        return content

    if isinstance(content, list):

        return "".join(
            block['text']

            for block in content
            if isinstance(block, dict)
            and isinstance(block.get('text'), str)
        )
    return ""

def process_langgraph_events(event: dict)->list[dict]:

    """
    Convert one LangGraph v2 stream event into
    zero or more application-level events.
    """

    app_events = []

    if event['type'] == 'messages':
        message, metadata = event['data']

        if metadata.get('langgraph_node') != 'model':
            return app_events

        if isinstance(message, AIMessageChunk):
            text = extract_text(message.content)

            if text:
                app_events.append({
                    "type" : 'token',
                    "content": text
                })

    elif event['type'] == 'updates':

        for node_name, update in event['data'].items():
            if not update:
                continue

            messages = update.get('messages', [])

            for message in messages:

                if isinstance(message, AIMessage):

                    for tool_call in message.tool_calls:
                        app_events.append({
                            'type':"tool_start",
                            'tool_name': tool_call["name"],
                            'args': tool_call['args'],
                            'tool_call_id': tool_call['id']
                        })
                elif isinstance(message, ToolMessage):
                    if getattr(message, 'status', 'success') == 'error':

                        app_events.append({
                            'type': "tool_error",
                            'tool_name': message.name,
                            'error': str(message.content),
                            'tool_call_id': message.tool_call_id
                        })
                    else:
                        app_events.append({
                            'type': 'tool_end',
                            'tool_name': message.name,
                            'output': message.content,
                            'tool_call_id': message.tool_call_id
                        })

    return app_events




