from datetime import datetime
from fastapi import APIRouter, File, Form, Query, UploadFile
from fastapi.responses import JSONResponse
from langchain_core.messages import HumanMessage

from app.agent import run_agent
from app.api.schemas import (
    AgentQueryRequest, AgentQueryResponse,
    BookingRequest, BookingResponse,
    DocumentQuestionRequest, DocumentQuestionResponse,
    FlightSearchRequest, FlightSearchResponse,
    MonitorRequest, MonitorResponse,
    MultiAgentRequest, MultiAgentResponse,
    ProfileResponse, ProfileUpdateRequest,
    WeatherRequest, WeatherResponse,
)
from app.storage import (
    UPLOADS_DIR,
    build_collection_name,
    generate_reference,
    sanitize_token,
    safe_pdf_filename,
)
from app.tools import search_flight
from app import database as db

router = APIRouter(prefix="/api/v1", tags=["Travel Agent"])
doc_managers = {}

DEFAULT_PROFILE = {
    "name": "", "home_airport": "",
    "preferred_airline": "", "email": "", "seat_preference": "",
}


def get_doc_manager(user_id: str):
    """Get or create document manager for a user."""
    from app.document_loader import DocumentManager
    safe_user = sanitize_token(user_id, default="traveler")
    if safe_user not in doc_managers:
        doc_managers[safe_user] = DocumentManager()
    return doc_managers[safe_user]


# ========== AGENT QUERY ==========
@router.post("/agent/query", response_model=AgentQueryResponse)
def agent_query(request: AgentQueryRequest):
    """Send any query to the AI travel agent."""
    try:
        user_profile = db.load_profile(request.user_id or "traveler")
        result = run_agent(request.query, user_profile=user_profile)
        return AgentQueryResponse(
            answer=result["answer"],
            tool_used=result.get("tool_used"),
            tool_result=result.get("tool_result"),
        )
    except Exception as e:
        return JSONResponse(
            status_code=500,
            content={"error": f"Agent query failed: {str(e)}"}
        )


# ========== SEARCH FLIGHT ==========
@router.post("/search-flight", response_model=FlightSearchResponse)
def search_flight_endpoint(request: FlightSearchRequest):
    """Search for available flights."""
    try:
        result = search_flight.invoke({
            "origin": request.origin.title(),
            "destination": request.destination.title(),
            "date": request.date,
        })
        data = result 
        if isinstance(data, dict) and "flights" in data and data["flights"]:
            first = data["flights"][0]
            return FlightSearchResponse(
                origin=request.origin.title(),
                destination=request.destination.title(),
                date=request.date,
                price=first.get("price", 0),
                flight_number=first.get("flight_number", "N/A"),
                status=first.get("status", "available"),
            )
        if isinstance(data, dict) and "error" not in data:
            return FlightSearchResponse(**data)
        return FlightSearchResponse(
            origin=request.origin.title(),
            destination=request.destination.title(),
            date=request.date,
            price=0.0, flight_number="N/A", status="not_found",
        )
    except Exception as e:
        return JSONResponse(
            status_code=500,
            content={"error": f"Flight search failed: {str(e)}"}
        )


# ========== BOOK FLIGHT ==========
@router.post("/book-flight", response_model=BookingResponse)
def book_flight_endpoint(request: BookingRequest):
    """Book a confirmed flight."""
    try:
        booking_reference = generate_reference()
        route = f"{request.origin.title()} to {request.destination.title()}"
        booking_record = {
            "booking_reference": booking_reference,
            "user_id": request.user_id or "traveler",
            "origin": request.origin.title(),
            "destination": request.destination.title(),
            "route": route,
            "date": request.date,
            "price": request.price,
            "status": "CONFIRMED",
        }
        db.save_booking(booking_record)
        return BookingResponse(
            booking_reference=booking_reference,
            status="CONFIRMED", route=route, price=request.price,
        )
    except Exception as e:
        return JSONResponse(
            status_code=500,
            content={"error": f"Booking failed: {str(e)}"}
        )


# ========== MONITOR PRICE ==========
@router.post("/monitor-price", response_model=MonitorResponse)
def monitor_price_endpoint(request: MonitorRequest):
    """Start monitoring a booking for price drops."""
    try:
        user_id = sanitize_token(request.user_id or "traveler", default="traveler")
        monitor_data = {
            "booking_reference": request.booking_reference,
            "route": request.route,
            "original_price": request.original_price,
            "threshold_price": round(request.original_price * 0.9, 2),
            "user_id": user_id,
            "status": "active",
        }
        db.save_monitor(monitor_data)
        return MonitorResponse(
            message=f"Monitoring started for {request.route}",
            alert_threshold=monitor_data["threshold_price"],
            status="active",
        )
    except Exception as e:
        return JSONResponse(
            status_code=500,
            content={"error": f"Monitor creation failed: {str(e)}"}
        )


# ========== WEATHER ==========
@router.post("/weather", response_model=WeatherResponse)
def weather_endpoint(request: WeatherRequest):
    """Get weather for a city."""
    try:
        from app.tools import get_weather
        result = get_weather.invoke(request.city)
        return WeatherResponse(city=request.city, weather=result)
    except Exception as e:
        return JSONResponse(
            status_code=500,
            content={"error": f"Weather lookup failed: {str(e)}"}
        )


# ========== PROFILE ==========
@router.get("/profile/{user_id}", response_model=ProfileResponse)
def get_profile(user_id: str):
    """Return saved profile for a user."""
    try:
        profile = db.load_profile(user_id)
        return ProfileResponse(user_id=user_id, **{**DEFAULT_PROFILE, **profile})
    except Exception as e:
        return JSONResponse(
            status_code=500,
            content={"error": f"Profile lookup failed: {str(e)}"}
        )


@router.put("/profile/{user_id}", response_model=ProfileResponse)
def update_profile(user_id: str, request: ProfileUpdateRequest):
    """Save a user profile."""
    try:
        payload = request.model_dump()
        db.save_profile(user_id, payload)
        return ProfileResponse(user_id=user_id, **payload)
    except Exception as e:
        return JSONResponse(
            status_code=500,
            content={"error": f"Profile update failed: {str(e)}"}
        )


# ========== BOOKINGS ==========
@router.get("/bookings/{user_id}")
def get_bookings(user_id: str):
    """Return booking history for a user."""
    try:
        bookings = db.get_bookings(user_id)
        return {"user_id": user_id, "bookings": bookings, "count": len(bookings)}
    except Exception as e:
        return JSONResponse(
            status_code=500,
            content={"error": f"Booking history lookup failed: {str(e)}"}
        )


@router.get("/booking/{booking_ref}")
def get_booking(booking_ref: str):
    """Get booking details by reference."""
    try:
        booking = db.get_booking(booking_ref)
        if booking:
            return booking
        return JSONResponse(
            status_code=404,
            content={"error": "Booking not found"}
        )
    except Exception as e:
        return JSONResponse(
            status_code=500,
            content={"error": f"Booking lookup failed: {str(e)}"}
        )


# ========== DOCUMENT UPLOAD (RAG) ==========
@router.post("/upload-document")
async def upload_document(
    user_id: str = Form("traveler"),
    file: UploadFile = File(...),
):
    """Upload a PDF document and process for Q&A."""
    try:
        if not file.filename or not file.filename.lower().endswith(".pdf"):
            return JSONResponse(status_code=400, content={"error": "Only PDF files are supported."})

        content = await file.read()
        file_name = safe_pdf_filename(file.filename, content)
        file_path = UPLOADS_DIR / file_name
        file_path.write_bytes(content)

        manager = get_doc_manager(user_id)
        manager.documents = []
        manager.load_pdf(str(file_path))

        if not manager.documents:
            return JSONResponse(status_code=400, content={"error": "Could not read the PDF."})

        manager.chunk_documents()
        manager.embed_chunks()
        manager.store_in_vectordb(collection_name=build_collection_name("documents", user_id))
        manager.store_in_vectordb(collection_name="user_documents")

        return {
            "message": f"'{file.filename}' processed successfully.",
            "filename": file_name,
            "pages": len(manager.documents),
            "chunks": len(manager.chunks) if hasattr(manager, "chunks") else 0,
        }
    except Exception as exc:
        return JSONResponse(status_code=500, content={"error": f"Document upload failed: {str(exc)}"})


# ========== ASK DOCUMENT (RAG) ==========
@router.post("/ask-document", response_model=DocumentQuestionResponse)
def ask_document(request: DocumentQuestionRequest):
    """Ask a question about uploaded documents."""
    try:
        from app.config import llm

        collection_name = build_collection_name("documents", request.user_id or "traveler")
        manager = get_doc_manager(request.user_id or "traveler")

        if not manager.load_collection(collection_name) and not manager.load_collection("user_documents"):
            return DocumentQuestionResponse(
                answer="No documents available. Upload a PDF first.", sources=[])

        search_results = manager.search_documents(request.question, k=3)
        if not search_results:
            return DocumentQuestionResponse(
                answer="I could not find relevant information in the documents.", sources=[])

        context = manager._format_context(search_results)
        prompt = (
            "Answer based only on this context. "
            "If the answer is not present, say it is not in the documents.\n\n"
            f"CONTEXT:\n{context}\n\nQUESTION: {request.question}\n\nANSWER:"
        )
        response = llm.invoke([HumanMessage(content=prompt)])

        sources = [{
            "source": r["metadata"].get("source", "unknown"),
            "page": r["metadata"].get("page", "unknown"),
        } for r in search_results]

        return DocumentQuestionResponse(answer=response.content, sources=sources)
    except Exception as exc:
        return JSONResponse(status_code=500, content={"error": f"Document query failed: {str(exc)}"})


# ========== MULTI-AGENT ==========
@router.post("/multi-agent")
def run_multi_agent(request: MultiAgentRequest):
    """Run the 4-agent CrewAI system with structured output."""
    try:
        from app.multi_agent import run_structured_crew
        result = run_structured_crew(request.origin, request.destination, request.date)
        return result
    except Exception as e:
        return JSONResponse(
            status_code=500,
            content={"error": f"Multi-agent execution failed: {str(e)}"}
        )

# ========== MONITORS ==========
@router.get("/monitors")
def list_monitors(user_id: str | None = Query(default=None)):
    """List all active price monitors."""
    try:
        monitors = db.get_monitors(user_id)
        return {"monitors": monitors, "count": len(monitors)}
    except Exception as e:
        return JSONResponse(
            status_code=500,
            content={"error": f"Monitor list failed: {str(e)}"}
        )


@router.get("/health")
def health():
    return {"status": "healthy", "version": "2.3"} 