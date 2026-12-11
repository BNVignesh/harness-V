from pydantic import BaseModel, Field
from langchain.tools import tool

class TextAnalyzerInput(BaseModel):
    text: str = Field(description= "Text to analyze")

@tool("text_analyzer", args_schema= TextAnalyzerInput)
def text_analyzer(text: str):
    """Analyze text and return word charecter and line count"""

    words = text.split()

    result = {
        "charecters": len(text),
        "charecters_without_spaces": len("".join(words)),
        "words": len(words),
        "lines" : len(text.splitlines()) if text else 0
    }

    return str(result)