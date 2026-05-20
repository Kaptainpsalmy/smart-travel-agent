import os
import json

from crewai import Agent, Crew, LLM, Process, Task
from crewai.tools import tool

from app.storage import generate_reference
from app.tools import calculate_discount, compare_prices, search_flight


def search_flight_wrapper(origin: str, destination: str, date: str) -> str:
    """Search for flights between two cities on a specific date."""
    result = search_flight.invoke({"origin": origin, "destination": destination, "date": date})
    return str(result)


def compare_prices_wrapper(prices: str) -> str:
    """Compare a list of flight prices and find the cheapest."""
    result = compare_prices.invoke({"prices": prices})
    return str(result)


def calculate_discount_wrapper(base_price: float, discount: float) -> str:
    """Calculate the new price after applying a discount percentage."""
    result = calculate_discount.invoke({"base_price": base_price, "discount": discount})
    return str(result)


def book_flight_wrapper(origin: str, destination: str, date: str, price: float) -> str:
    """Book a flight and return confirmation with a reference number."""
    booking_ref = generate_reference()
    return (
        f"CONFIRMED: Flight {origin} to {destination} on {date} "
        f"for ${price}. Booking reference: {booking_ref}"
    )


def notify_user_wrapper(booking_ref: str, route: str, price: float) -> str:
    """Notify the user about a confirmed booking."""
    return f"User notified. Booking {booking_ref}: {route} for ${price}."


search_flight_tool = tool(search_flight_wrapper)
compare_prices_tool = tool(compare_prices_wrapper)
calculate_discount_tool = tool(calculate_discount_wrapper)
book_flight_tool = tool(book_flight_wrapper)

groq_llm = LLM(
    model=os.getenv("CREWAI_MODEL", "groq/qwen/qwen3-32b"),
    api_key=os.getenv("GROQ_API_KEY"),
)

research_agent = Agent(
    role="Flight Researcher",
    goal="Search for available flights based on user requirements.",
    backstory="You find flights using the provided origin, destination, and date.",
    tools=[search_flight_tool],
    llm=groq_llm,
    verbose=True,
    allow_delegation=False,
)

price_agent = Agent(
    role="Price Analyst",
    goal="Find the cheapest flight and apply discounts.",
    backstory="You analyze prices and apply the available discount accurately.",
    tools=[compare_prices_tool, calculate_discount_tool],
    llm=groq_llm,
    verbose=True,
    allow_delegation=False,
)

booking_agent = Agent(
    role="Booking Specialist",
    goal="Confirm the booking using the information provided by previous agents.",
    backstory="You create a booking confirmation using the exact approved trip details.",
    tools=[book_flight_tool],
    llm=groq_llm,
    verbose=True,
    allow_delegation=False,
)

notification_agent = Agent(
    role="Notification Specialist",
    goal="Notify users about bookings and price alerts.",
    backstory="You communicate booking outcomes clearly and professionally.",
    tools=[tool(notify_user_wrapper)],
    llm=groq_llm,
    verbose=True,
    allow_delegation=False,
)

research_task = Task(
    description=(
        "Search for flights from {origin} to {destination} on {date}. "
        "Return the flight details including origin, destination, date, AND price."
    ),
    agent=research_agent,
    expected_output="Flight details with origin, destination, date, and price.",
)

price_task = Task(
    description=(
        "Take the flight found and apply a 10 percent discount to the price. "
        "Return the origin, destination, date, original price, AND discounted price."
    ),
    agent=price_agent,
    expected_output="Flight details with original AND discounted price.",
    context=[research_task],
)

booking_task = Task(
    description=(
        "Book the flight using the exact origin, destination, date, and final price "
        "provided by the Price Analyst. Return the booking reference number."
    ),
    agent=booking_agent,
    expected_output="Booking confirmation with reference number.",
    context=[price_task],
)

notification_task = Task(
    description="Notify the user about the confirmed booking reference, route, and price.",
    agent=notification_agent,
    expected_output="User notification confirmation.",
    context=[booking_task],
)

travel_crew = Crew(
    agents=[research_agent, price_agent, booking_agent, notification_agent],
    tasks=[research_task, price_task, booking_task, notification_task],
    process=Process.sequential,
    verbose=True,
)


# ── Structured Output ──────────────────────────────────

def parse_agent_results(raw_output: str) -> dict:
    """
    Parse the raw CrewAI output into structured data for the UI.
    Extracts: flights, price, discount, booking_ref
    """
    import re
    
    result = {
        "flights": [],
        "original_price": None,
        "discounted_price": None,
        "savings": None,
        "booking_ref": None,
        "route": None,
        "date": None,
        "raw": raw_output,
    }
    
    # Extract prices from output
    prices = re.findall(r'\$?(\d+\.?\d*)', raw_output)
    if prices:
        prices = [float(p) for p in prices if float(p) > 10]
        if len(prices) >= 2:
            result["original_price"] = max(prices)
            result["discounted_price"] = min(prices)
            result["savings"] = round(max(prices) - min(prices), 2)
        elif prices:
            result["discounted_price"] = prices[0]
    
    # Extract booking reference
    ref_match = re.search(r'BK[A-Z0-9]{4,8}', raw_output)
    if ref_match:
        result["booking_ref"] = ref_match.group(0)
    
    # Extract route
    route_match = re.search(r'(\w+)\s*(?:to|→)\s*(\w+)', raw_output)
    if route_match:
        result["route"] = f"{route_match.group(1)} → {route_match.group(2)}"
    
    return result


def run_structured_crew(origin: str, destination: str, date: str) -> dict:
    """Run the multi-agent crew and return structured results."""
    raw = travel_crew.kickoff(inputs={
        "origin": origin,
        "destination": destination,
        "date": date,
    })
    
    result = parse_agent_results(str(raw))
    result["route"] = result["route"] or f"{origin.title()} → {destination.title()}"
    result["date"] = date
    
    return result


if __name__ == "__main__":
    result = run_structured_crew("Lagos", "London", "tomorrow")
    print(json.dumps(result, indent=2))