import os
import certifi
from dotenv import load_dotenv

load_dotenv(override=True)

os.environ["SSL_CERT_FILE"] = certifi.where()
os.environ["REQUESTS_CA_BUNDLE"] = certifi.where()

from typing import TypedDict, Annotated
import operator
import uuid
import asyncio

from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from langchain_core.messages import (
    AnyMessage,
    HumanMessage,
    AIMessage,
    SystemMessage,
)
from langchain_groq import ChatGroq
#from tools.tavily_tool import tavily_search
#from tools.flight_tool import search_flights
from mcp_client import tavily_mcp_search, aviation_mcp_call, extract_destination, forecast_mcp_call, weather_mcp_call

def get_database_url():
    database_url = os.getenv("DATABASE_URL")

    if not database_url:
        raise ValueError(
            "DATABASE_URL is missing. Please add it in your .env file."
        )

    if "sslmode" not in database_url:
        separator = "&" if "?" in database_url else "?"
        database_url = f"{database_url}{separator}sslmode=require"

    return database_url

GROQ_API_KEY = os.getenv("GROQ_API_KEY")
if not GROQ_API_KEY:
    raise ValueError(
        "GROQ_API_KEY is missing. Please add it in your .env file."
    )

llm = ChatGroq(
    model="openai/gpt-oss-20b",
    api_key=GROQ_API_KEY
)

class TravelState(TypedDict):
    messages: Annotated[list[AnyMessage], operator.add]
    user_query: str
    flight_results: str
    hotel_results: str
    weather_results: str
    itinerary: str
    final_response: str
    llm_calls: int

# Flight Tool Router Prompt
FLIGHT_AGENT_PROMPT = """
You are a travel flight expert.

User Query:
{query}

Airport Information:
{airport_data}

Airline Information:
{airline_data}

Generate:

1. Likely departure airport
2. Likely arrival airport
3. Airlines serving this route
4. Typical flight duration
5. Estimated airfare range
6. Peak season pricing warning
7. Booking advice

Return concise travel guidance.
"""

# Flight Agent
def flight_agent(state: TravelState):

    print("\nINSIDE FLIGHT AGENT\n")

    query = state["user_query"]

    try:

        airports = asyncio.run(
            aviation_mcp_call(
                "list_airports"
            )
        )

        airlines = asyncio.run(
            aviation_mcp_call(
                "list_airlines"
            )
        )

        print("\nAIRPORTS:", airports)
        print("\nAIRLINES:", airlines)

        prompt = FLIGHT_AGENT_PROMPT.format(
            query=query,
            airport_data=str(airports)[:2000],
            airline_data=str(airlines)[:2000]
        )

        response = llm.invoke([
            SystemMessage(
                content="You are an expert travel flight planner."
            ),
            HumanMessage(content=prompt)
        ])

        flight_data = response.content

    except Exception as e:

        flight_data = f"Flight information unavailable: {str(e)}"

    return {
        "flight_results": flight_data,
        "messages": [
            AIMessage(
                content="Flight recommendations generated"
            )
        ],
        "llm_calls": state.get("llm_calls", 0) + 1
    }

async def hotel_agent(state: TravelState):
    query = f"Best hotels in {state['user_query']}"
    #hotel_data = tavily_search(query)
    hotel_results = await tavily_mcp_search(query)
    return {
        "hotel_results": str(hotel_results)[:3000],
        "messages": [
            AIMessage(content="Hotel results fetched.")
        ],
        "llm_calls": state.get("llm_calls", 0) + 1
    }

####################
# Weather Agent
####################

def weather_agent(state: TravelState):

    try:

        city = extract_destination(
            state["user_query"]
        )

        print("\nDESTINATION:", city)

        weather_data = asyncio.run(
            weather_mcp_call(city)
        )

        forecast_data = asyncio.run(
            forecast_mcp_call(city)
        )

        weather_results = f"""
Current Weather:
{weather_data}

Forecast:
{forecast_data}
"""

    except Exception as e:

        weather_results = f"Weather information unavailable: {str(e)}"

    return {
        "weather_results": str(weather_results)[:1500],
        "messages": [
            AIMessage(content="Weather results fetched.")
        ],
        "llm_calls": state.get("llm_calls", 0) + 1
    }

def itinerary_agent(state: TravelState):
    prompt = f"""
Create a complete travel itinerary.

User Query:
{state['user_query']}

Flight Results:
{str(state['flight_results'])[:1500]}

Hotel Results:
{str(state['hotel_results'])[:2000]}

Weather Results:
{str(state['weather_results'])[:800]}

Make the itinerary practical, budget-aware, and easy to follow.
"""

    response = llm.invoke([
        SystemMessage(content="You are an expert travel planner."),
        HumanMessage(content=prompt)
    ])

    return {
        "itinerary": response.content,
        "messages": [response],
        "llm_calls": state.get("llm_calls", 0) + 1
    }

def final_agent(state: TravelState):
    final_prompt = f"""
Generate a final travel response for the user.

User Request:
{state['user_query']}

Flight Results:
{str(state['flight_results'])[:1200]}

Hotel Results:
{str(state['hotel_results'])[:1200]}

Weather Results:
{str(state['weather_results'])[:800]}

Itinerary:
{str(state['itinerary'])[:2500]}

Format the final answer beautifully using these sections:

1. Summary of the trip
2. Flight details
3. Hotel details
4. Weather details
5. Day-wise itinerary
6. Estimate of total cost
7. Final recommendations and tips for the trip

Important:
- Be clear and practical.
- Mention that live flight API may not provide ticket prices if pricing is unavailable.
- Keep the response useful for real travel planning.
"""
    final_response = llm.invoke([
        SystemMessage(content="You are an expert travel planner."),
        HumanMessage(content=final_prompt)
    ])

    return {
        "final_response": final_response.content,
        "messages": [final_response],
        "llm_calls": state.get("llm_calls", 0) + 1
    }

graph = StateGraph(TravelState)

graph.add_node("flight_agent", flight_agent)
graph.add_node("hotel_agent", hotel_agent)
graph.add_node("weather_agent", weather_agent)
graph.add_node("itinerary_agent", itinerary_agent)
graph.add_node("final_agent", final_agent)

graph.add_edge(START, "flight_agent")
graph.add_edge("flight_agent", "hotel_agent")
graph.add_edge("hotel_agent", "weather_agent")
graph.add_edge("weather_agent", "itinerary_agent")
graph.add_edge("itinerary_agent", "final_agent")
graph.add_edge("final_agent", END)

DATABASE_URL = get_database_url()

async def run_travel_agent(user_input: str, thread_id: str, final_response: str | None = None):
    if not thread_id:
        thread_id = f"user_{uuid.uuid4().hex}"

    config = {
        "configurable": {
            "thread_id": thread_id or "default"
        }
    }

    async with AsyncPostgresSaver.from_conn_string(DATABASE_URL) as checkpointer:
        await checkpointer.setup()
        travel_graph = graph.compile(checkpointer=checkpointer)

        result = await travel_graph.ainvoke(
            {
                "messages": [
                    HumanMessage(content=user_input)
                ],
                "user_query": user_input,
                "flight_results": "",
                "hotel_results": "",
                "weather_results": "",
                "itinerary": "",
                "final_response": "",
                "llm_calls": 0
            },
            config=config
        )

    final_answer = result["messages"][-1].content

    return {
        "thread_id": thread_id,
        "final_answer": final_answer,
        "flight_results": result["flight_results"],
        "hotel_results": result["hotel_results"],
        "weather_results": result["weather_results"],
        "itinerary": result["itinerary"],
        "llm_calls": result["llm_calls"]
    }