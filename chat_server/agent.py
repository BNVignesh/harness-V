from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain.agents.middleware import SummarizationMiddleware 

load_dotenv()

llm = ChatGoogleGenerativeAI(
    model = "gemini-3.5-flash-lite"
)

def build_agent(checkpointer):
    agent = create_agent(
        model = llm, 
        system_prompt = "You are any helpful AI assistent",
        middleware = [
            SummarizationMiddleware(
                model = llm,
                trigger = ("tokens", 1000),
                keep = ("messages", 2)

            )
        ],
        checkpointer= checkpointer
    )

    return agent





