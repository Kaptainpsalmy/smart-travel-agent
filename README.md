# Smart Travel Agent

Smart Travel Agent is a Streamlit and FastAPI application for flight search, booking, price monitoring, and document question answering.

## What It Includes

- Natural-language assistant backed by LangChain tools
- Flight search with live API fallback to simulated data
- Booking flow with persistent booking history
- Background price monitoring for saved bookings
- PDF upload and retrieval-augmented question answering
- Editable traveler profile stored on the backend

## Project Structure

```text
smart_travel_agent/
├── app/
│   ├── api/
│   ├── agent.py
│   ├── api_agent.py
│   ├── document_loader.py
│   ├── memory_manager.py
│   ├── monitor_loop.py
│   ├── real_tools.py
│   ├── storage.py
│   └── tools.py
├── assets/
├── docs/
├── streamlit_app.py
└── requirements.txt
```

## Setup

1. Create and activate a virtual environment.
2. Install dependencies.

```bash
pip install -r requirements.txt
```

3. Copy the example environment file and update the values.

```bash
copy .env.example .env
```

4. Add your API keys to `.env`.

## Environment Variables

Required or commonly used values:

```env
GROQ_API_KEY=your_groq_api_key
GROQ_BASE_URL=https://api.groq.com/openai/v1
GROQ_MODEL=llama-3.3-70b-versatile

AVIATIONSTACK_API_KEY=your_aviationstack_key
OPENWEATHER_API_KEY=your_openweather_key

PORT=8000
API_URL=http://localhost:8000
DEFAULT_USER_ID=local-traveler

ENABLE_PRICE_MONITOR=true
MONITOR_CHECK_INTERVAL=15
CORS_ALLOWED_ORIGINS=http://localhost:8501,http://127.0.0.1:8501
```

## Run the Backend

```bash
python -m app.api_agent
```

The API will start on `http://localhost:8000`.

## Run the Frontend

Open a second terminal and start Streamlit:

```bash
streamlit run streamlit_app.py
```

The frontend will open on `http://localhost:8501`.

## Notes

- Uploaded PDFs are stored in `uploaded_docs/`.
- Monitor data is stored in `monitors/`.
- Profile, summary, and booking history data are stored in `memory/`.
- Vector data is stored in `vector_memory/`.

## Next Improvements

- Add authentication if you want multi-user access beyond local development.
- Replace the simulated flight pricing fallback with a booking-grade provider.
- Add automated tests for API routes and document upload workflows.
# smart-travel-agent
