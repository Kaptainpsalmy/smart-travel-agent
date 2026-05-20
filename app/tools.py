from datetime import datetime

from langchain.tools import tool

from app import database as db
from app.real_tools import get_real_weather, search_real_flights
from app.storage import generate_reference


@tool
def get_weather(city: str) -> str:
    """Get real weather information for a city."""
    return get_real_weather(city)


@tool
def search_flight(origin: str, destination: str, date: str) -> dict:
    """Search for flights between two cities on a specific date."""
    origin = origin.strip().title()
    destination = destination.strip().title()
    return search_real_flights(origin, destination, date)


@tool
def compare_prices(prices: str) -> dict:
    """Compare a comma-separated list of prices and find the cheapest."""
    try:
        price_list = [float(part.strip().replace("$", "")) for part in prices.split(",")]
    except ValueError:
        return {"error": f"Cannot parse prices: {prices}"}

    return {
        "all_prices": price_list,
        "cheapest": min(price_list),
        "count": len(price_list),
    }


@tool
def calculate_discount(base_price: float, discount: float) -> dict:
    """Calculate the new price after a discount percentage."""
    new_price = base_price * (1 - discount / 100)
    return {
        "original_price": base_price,
        "discount_percentage": discount,
        "final_price": round(new_price, 2),
        "savings": round(base_price - new_price, 2),
    }


@tool
def book_flight(origin: str, destination: str, date: str, price: float) -> dict:
    """Book a flight and return a booking reference."""
    booking_ref = generate_reference()
    return {
        "status": "CONFIRMED",
        "booking_reference": booking_ref,
        "route": f"{origin} to {destination}",
        "date": date,
        "price": price,
    }


@tool
def monitor_price(
    booking_ref: str, route: str, original_price: float, user_id: str = "traveler"
) -> dict:
    """Start monitoring a flight booking for price drops."""
    monitor_data = {
        "booking_reference": booking_ref,
        "route": route,
        "original_price": original_price,
        "threshold_price": round(original_price * 0.9, 2),
        "user_id": user_id,
        "status": "active",
    }
    db.save_monitor(monitor_data)
    return {
        "message": f"Monitoring started for {route}",
        "alert_threshold": monitor_data["threshold_price"],
    }


@tool
def send_alert(
    user_id: str, booking_ref: str, route: str, old_price: float, new_price: float
) -> dict:
    """Send a price drop alert to the user."""
    savings = round(old_price - new_price, 2)
    drop_percent = round((savings / old_price) * 100, 1)
    return {
        "alert": f"Price drop detected for {booking_ref}",
        "route": route,
        "old_price": old_price,
        "new_price": new_price,
        "savings": savings,
        "drop_percent": drop_percent,
        "channels": ["Email", "SMS"],
    }


@tool
def check_monitor_status(booking_ref: str) -> dict:
    """Check the status of a monitored booking."""
    monitor = db.get_monitor(booking_ref)
    if not monitor:
        return {"error": f"No monitor found for {booking_ref}"}
    return monitor


tools = [
    get_weather,
    search_flight,
    compare_prices,
    calculate_discount,
    book_flight,
    monitor_price,
    send_alert,
    check_monitor_status,
]