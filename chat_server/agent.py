from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain.agents.middleware import SummarizationMiddleware 

load_dotenv()

llm = ChatGoogleGenerativeAI(
    model = "gemini-3.5-flash-lite"
)

def build_agent(checkpointer, tools):
    agent = create_agent(
        model = llm, 
        tools = tools,
        system_prompt = """You are a helpful AI assistant.

        You have access to tools that can help you answer questions.
        Use them whenever they are relevant.

        Do not invent tool results.""",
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





