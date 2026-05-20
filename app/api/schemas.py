from pydantic import BaseModel
from typing import Optional, List


class FlightSearchRequest(BaseModel):
    origin: str
    destination: str
    date: str


class FlightSearchResponse(BaseModel):
    origin: str
    destination: str
    date: str
    price: float
    flight_number: str
    status: str


class BookingRequest(BaseModel):
    origin: str
    destination: str
    date: str
    price: float
    user_id: Optional[str] = "traveler"


class BookingResponse(BaseModel):
    booking_reference: str
    status: str
    route: str
    price: float


class MonitorRequest(BaseModel):
    booking_reference: str
    route: str
    original_price: float
    user_id: Optional[str] = "traveler"


class MonitorResponse(BaseModel):
    message: str
    alert_threshold: float
    status: str


class WeatherRequest(BaseModel):
    city: str


class WeatherResponse(BaseModel):
    city: str
    weather: str


class AgentQueryRequest(BaseModel):
    query: str
    user_id: Optional[str] = "traveler"


class AgentQueryResponse(BaseModel):
    answer: str
    tool_used: Optional[str] = None
    tool_result: Optional[dict] = None


class DocumentQuestionRequest(BaseModel):
    question: str
    user_id: Optional[str] = "traveler"


class DocumentQuestionResponse(BaseModel):
    answer: str
    sources: List[dict] = []


class ProfileUpdateRequest(BaseModel):
    name: Optional[str] = ""
    home_airport: Optional[str] = ""
    preferred_airline: Optional[str] = ""
    email: Optional[str] = ""
    seat_preference: Optional[str] = ""


class ProfileResponse(BaseModel):
    user_id: str
    name: str = ""
    home_airport: str = ""
    preferred_airline: str = ""
    email: str = ""
    seat_preference: str = ""


class MultiAgentRequest(BaseModel):
    origin: str
    destination: str
    date: str


class MultiAgentResponse(BaseModel):
    result: str
    agents_used: List[str] = []