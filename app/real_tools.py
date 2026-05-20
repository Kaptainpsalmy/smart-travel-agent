import os
import random
from datetime import datetime

import requests


from dotenv import load_dotenv
load_dotenv()

AVIATIONSTACK_KEY = os.getenv("AVIATIONSTACK_API_KEY", "")
OPENWEATHER_KEY = os.getenv("OPENWEATHER_API_KEY", "")


def search_real_flights(origin: str, destination: str, date: str | None = None) -> dict:
    """
    Search for flights using AviationStack with simulated fallback.
    """
    if not AVIATIONSTACK_KEY:
        return _simulated_flight_search(origin, destination, date)

    try:
        response = requests.get(
            "https://api.aviationstack.com/v1/flights",
            params={
                "access_key": AVIATIONSTACK_KEY,
                "dep_iata": _get_airport_code(origin),
                "arr_iata": _get_airport_code(destination),
            },
            timeout=10,
        )
        response.raise_for_status()
        data = response.json()
    except requests.RequestException:
        return _simulated_flight_search(origin, destination, date)

    if "data" not in data or not data["data"]:
        return _simulated_flight_search(origin, destination, date)

    flights = []
    for flight in data["data"][:5]:
        flights.append(
            {
                "flight_number": flight.get("flight", {}).get("iata", "N/A"),
                "airline": flight.get("airline", {}).get("name", "N/A"),
                "departure": flight.get("departure", {}).get("airport", origin),
                "arrival": flight.get("arrival", {}).get("airport", destination),
                "status": flight.get("flight_status", "unknown"),
                "date": date or datetime.now().strftime("%Y-%m-%d"),
                "price": _estimate_price(origin, destination),
            }
        )

    if flights:
        return {"flights": flights, "count": len(flights), "source": "AviationStack API"}

    return _simulated_flight_search(origin, destination, date)


def get_real_weather(city: str) -> str:
    """
    Get weather from OpenWeatherMap with fallback for compound city names.
    """
    if not OPENWEATHER_KEY:
        return f"The weather in {city.title()} is 29°C and sunny. Simulated data."

    # Try variations of the city name (e.g. "Sango-Otta" → try "Sango")
    city_variations = [
        city,
        city.split("-")[0].strip(),
        city.split(" ")[0].strip(),
        city.replace("-", " "),
    ]
    
    for attempt in city_variations:
        if not attempt:
            continue
        try:
            response = requests.get(
                "https://api.openweathermap.org/data/2.5/weather",
                params={"q": attempt, "appid": OPENWEATHER_KEY, "units": "metric"},
                timeout=10,
            )
            data = response.json()
            
            if data.get("main"):
                temp = data["main"]["temp"]
                desc = data["weather"][0]["description"]
                humidity = data["main"]["humidity"]
                wind = data["wind"]["speed"]
                actual_city = data.get("name", attempt)
                
                return (
                    f"{actual_city}: {temp}°C, {desc}\n"
                    f"Humidity: {humidity}%\n"
                    f"Wind: {wind} m/s"
                )
        except Exception:
            continue

    return f"The weather in {city.title()} is currently unavailable."

def _get_airport_code(city: str) -> str:
    """Convert city name to IATA airport code."""
    codes = {
        # Nigeria
        "lagos": "LOS", "abuja": "ABV", "kano": "KAN",
        "port harcourt": "PHC", "enugu": "ENU", "benin city": "BNI",
        "abeokuta": "LOS", "ilorin": "ILR", "calabar": "CBQ",
        
        # Africa
        "accra": "ACC", "nairobi": "NBO", "cairo": "CAI",
        "johannesburg": "JNB", "cape town": "CPT", "addis ababa": "ADD",
        
        # Europe
        "london": "LHR", "paris": "CDG", "frankfurt": "FRA",
        "berlin": "BER", "munich": "MUC", "hamburg": "HAM",
        "germany": "FRA", "amsterdam": "AMS", "rome": "FCO",
        "madrid": "MAD", "barcelona": "BCN", "istanbul": "IST",
        
        # Middle East
        "dubai": "DXB", "doha": "DOH", "abu dhabi": "AUH",
        "riyadh": "RUH", "jeddah": "JED",
        
        # Asia
        "singapore": "SIN", "hong kong": "HKG", "tokyo": "NRT",
        "bangkok": "BKK", "kuala lumpur": "KUL", "seoul": "ICN",
        "mumbai": "BOM", "delhi": "DEL",
        
        # Americas
        "new york": "JFK", "los angeles": "LAX", "chicago": "ORD",
        "toronto": "YYZ", "sao paulo": "GRU", "mexico city": "MEX",
        
        # Australia
        "sydney": "SYD", "melbourne": "MEL", "brisbane": "BNE",
    }
    
    city_lower = city.lower().strip()
    
    # Direct match
    if city_lower in codes:
        return codes[city_lower]
    
    # Partial match (e.g., "new york city" → "new york")
    for key in codes:
        if key in city_lower or city_lower in key:
            return codes[key]
    
    # Return first 3 letters uppercase as fallback
    return city_lower[:3].upper()

def _estimate_price(origin: str, destination: str) -> float:
    """Estimate flight price based on route distance."""
    base_prices = {
        ("Lagos", "London"): 750,
        ("Lagos", "Dubai"): 690,
        ("Lagos", "New York"): 1200,
        ("New York", "Paris"): 650,
        ("Tokyo", "Sydney"): 900,
        ("London", "Paris"): 200,
        ("Dubai", "London"): 550,
    }
    base = base_prices.get((origin.strip().title(), destination.strip().title()), 700)
    return round(base * random.uniform(0.85, 1.15), 2)


def _simulated_flight_search(origin: str, destination: str, date: str | None = None) -> dict:
    """Simulated flight search used when live data is unavailable."""
    base_prices = {
        ("Lagos", "London"): [750, 820, 690],
        ("Lagos", "Dubai"): [690, 780, 720],
        ("Lagos", "New York"): [1200, 1350, 1100],
        ("New York", "Paris"): [650, 720, 580],
        ("Tokyo", "Sydney"): [900, 950, 870],
        ("London", "Paris"): [200, 250, 180],
        ("Dubai", "London"): [550, 600, 520],
    }

    prices = base_prices.get(
        (origin.strip().title(), destination.strip().title()),
        [500, 600, 450],
    )
    airlines = [
        "Emirates",
        "Qatar Airways",
        "Delta",
        "British Airways",
        "Turkish Airlines",
    ]

    results = []
    for index, price in enumerate(prices, start=1):
        results.append(
            {
                "flight_number": f"FL{index:03d}",
                "airline": airlines[(index - 1) % len(airlines)],
                "origin": origin.strip().title(),
                "destination": destination.strip().title(),
                "price": round(price * random.uniform(0.9, 1.1), 2),
                "date": date or datetime.now().strftime("%Y-%m-%d"),
                "status": "available",
            }
        )

    return {"flights": results, "count": len(results), "source": "Simulated data"}
