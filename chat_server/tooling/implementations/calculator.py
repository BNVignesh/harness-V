from pydantic import BaseModel, Field
from typing import Literal
from langchain.tools import tool

class CalculatorInput(BaseModel):
    a:float = Field(description= "this is first input field")
    b: float = Field(description= "this is second input field")
    operation: Literal["add", "subtract", "multiply", "divide"] = Field(description= "select a operation for the the available list")

@tool("calculator", args_schema = CalculatorInput)
def calculator(a: float, b: float, operation: Literal["add", "subtract", "multiply", "divide"])->str:
    """perform basic arithmatic operations"""

    operations = {
        "add": lambda: a+b,
        "subtract": lambda: a - b,
        "multiply": lambda: a * b,
        "divide": lambda: a/b
    }

    if(operation == "divide" and b == 0):
        raise ValueError("Division by 0 is not possible")

    result = operations[operation]()

    return str(result)
    

