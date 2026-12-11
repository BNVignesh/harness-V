from datetime import datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, Field
from langchain.tools import tool

class DateTimeInput(BaseModel):
    timezone:str = Field(
        default= "Asia/kolkata",
        description= "Timezone name ex: Asia/kolkata or UTC"
    )

@tool("get_datetime", args_schema=DateTimeInput)
def get_datetime(timezone:str = "Asia/Kolkata")->str:
    """Get the current date and time in a specified timezone."""
    try:
        currrent_time = datetime.now(ZoneInfo(timezone))
    except ZoneInfoNotFoundError:
        raise ValueError(f"Unknown timezone {timezone}")

    return currrent_time.isoformat()
