"""
Smart Travel Agent — Professional Streamlit UI
6 tabs: Agent Chat | Flight Search | Multi-Agent | Price Monitor | Document Q&A | Profile
"""

import os
import requests
import streamlit as st
from datetime import date, datetime

# ── Config ──────────────────────────────────────────────
API_URL = os.getenv("API_URL", "http://localhost:8000").rstrip("/")

st.set_page_config(
    page_title="Smart Travel Agent",
    page_icon="✈️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Session State ───────────────────────────────────────
DEFAULTS = {
    "chat_history": [],
    "bookings": [],
    "monitors": [],
    "last_search": None,
    "last_uploaded": None,
    "last_doc_result": None,
    "user_id": "samuel",
}
for key, val in DEFAULTS.items():
    if key not in st.session_state:
        st.session_state[key] = val


# ── Helpers ─────────────────────────────────────────────
def api_post(endpoint: str, data=None, files=None, timeout=30):
    try:
        if files:
            resp = requests.post(f"{API_URL}{endpoint}", files=files, data=data, timeout=timeout)
        else:
            resp = requests.post(f"{API_URL}{endpoint}", json=data, timeout=timeout)
        return resp.json()
    except Exception as e:
        return {"error": str(e)}


def api_get(endpoint: str):
    try:
        return requests.get(f"{API_URL}{endpoint}", timeout=10).json()
    except Exception as e:
        return {"error": str(e)}


# ── Sidebar ─────────────────────────────────────────────
with st.sidebar:
    st.markdown("## Smart Travel Agent")
    st.caption("Multi-Agent AI for Travel")
    st.divider()

    page = st.radio(
        "Navigate",
        ["Agent Chat", "Flight Search", "Multi-Agent", "Price Monitor", "Document Q&A", "Profile"],
        label_visibility="collapsed",
    )

    st.divider()
    st.caption(f"API: `{API_URL}`")
    if st.button("Clear Chat", use_container_width=True):
        st.session_state.chat_history = []
        st.rerun()


# ══════════════════════════════════════════════════════════
# PAGE 1 — AGENT CHAT
# ══════════════════════════════════════════════════════════
if page == "Agent Chat":
    st.title("Agent Chat")
    st.caption("Talk to the AI travel agent — it automatically decides which tools to use.")

    for msg in st.session_state.chat_history:
        with st.chat_message(msg["role"]):
            st.write(msg["content"])
            if msg.get("tool"):
                st.caption(f"Tool: {msg['tool']}")

    if prompt := st.chat_input("Ask about flights, weather, or travel..."):
        st.session_state.chat_history.append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.write(prompt)

        with st.spinner("Thinking..."):
            result = api_post("/api/v1/agent/query", {"query": prompt, "user_id": st.session_state.user_id})

        answer = result.get("answer", "Sorry, I could not process that.")
        tool = result.get("tool_used")

        with st.chat_message("assistant"):
            st.write(answer)
            if tool:
                st.caption(f"Tool: {tool}")

        st.session_state.chat_history.append({"role": "assistant", "content": answer, "tool": tool})


# ══════════════════════════════════════════════════════════
# PAGE 2 — FLIGHT SEARCH
# ══════════════════════════════════════════════════════════
elif page == "Flight Search":
    st.title("Flight Search & Book")
    st.caption("Search flights, book, or start price monitoring.")

    c1, c2, c3 = st.columns(3)
    with c1:
        origin = st.text_input("From", "Lagos")
    with c2:
        destination = st.text_input("To", "Dubai")
    with c3:
        travel_date = st.date_input("Date", value=date.today())

    if st.button("Search Flights", type="primary", use_container_width=True):
        with st.spinner("Searching..."):
            result = api_post("/api/v1/search-flight", {
                "origin": origin, "destination": destination, "date": travel_date.isoformat()
            })
        st.session_state.last_search = {"params": {"origin": origin, "destination": destination, "date": travel_date.isoformat()}, "result": result}

    if st.session_state.last_search:
        s = st.session_state.last_search
        result = s["result"]
        params = s["params"]

        if result.get("error") or result.get("price", 0) <= 0:
            st.warning("No flights found. Try Lagos to London or Lagos to Dubai.")
        else:
            price = float(result.get("price", 0))
            disc = round(price * 0.9, 2)

            st.success("Flight Found")
            st.table({
                "Flight": result.get("flight_number", "N/A"),
                "Route": f"{params['origin'].title()} → {params['destination'].title()}",
                "Date": params["date"],
                "Price": f"${price:,.2f}",
                "Status": result.get("status", "available"),
            })

            st.info(f"10% discount available: **${disc:,.2f}** (save ${price - disc:,.2f})")

            bc1, bc2 = st.columns(2)
            with bc1:
                if st.button("Book Now", type="primary", use_container_width=True):
                    bk = api_post("/api/v1/book-flight", {
                        "origin": params["origin"].title(),
                        "destination": params["destination"].title(),
                        "date": params["date"],
                        "price": disc,
                        "user_id": st.session_state.user_id,
                    })
                    if bk.get("booking_reference"):
                        st.session_state.bookings.append({
                            "ref": bk["booking_reference"],
                            "route": bk["route"],
                            "date": params["date"],
                            "price": disc,
                        })
                        st.success(f"Booked! Reference: **{bk['booking_reference']}**")
                    else:
                        st.error(bk.get("error", "Booking failed."))

            with bc2:
                if st.button("Monitor Price", use_container_width=True):
                    mon_ref = f"MON-{params['origin'][:3].upper()}-{params['destination'][:3].upper()}-{datetime.now().strftime('%Y%m%d%H%M%S')}"
                    mon = api_post("/api/v1/monitor-price", {
                        "booking_reference": mon_ref,
                        "route": f"{params['origin'].title()} to {params['destination'].title()}",
                        "original_price": disc,
                        "user_id": st.session_state.user_id,
                    })
                    if mon.get("status") == "active":
                        st.success(f"Monitoring started. Ref: {mon_ref}")
                    else:
                        st.error(mon.get("error", "Could not start monitoring."))


# ══════════════════════════════════════════════════════════
# PAGE 3 — MULTI-AGENT
# ══════════════════════════════════════════════════════════
elif page == "Multi-Agent":
    st.title("Multi-Agent System")
    st.caption("4 specialized AI agents collaborate on your request.")

    c1, c2, c3 = st.columns(3)
    with c1:
        origin = st.text_input("From", "Lagos", key="ma_origin")
    with c2:
        destination = st.text_input("To", "London", key="ma_dest")
    with c3:
        travel_date = st.text_input("Date", "tomorrow", key="ma_date")

    if st.button("Run Multi-Agent Crew", type="primary", use_container_width=True):
        progress_bar = st.progress(0)
        status_text = st.empty()
        
        status_text.markdown("**Flight Researcher** is searching for flights...")
        progress_bar.progress(25)
        
        status_text.markdown("**Price Analyst** is comparing prices and applying discounts...")
        progress_bar.progress(50)
        
        status_text.markdown("**Booking Specialist** is confirming your reservation...")
        progress_bar.progress(75)
        
        status_text.markdown("**Notification Specialist** is sending confirmation...")
        progress_bar.progress(90)
        
        result = api_post("/api/v1/multi-agent", {
            "origin": origin, "destination": destination, "date": travel_date
        }, timeout=120)
        
        progress_bar.progress(100)
        
        if result.get("error"):
            status_text.error(f"Failed: {result['error']}")
        else:
            status_text.success("All 4 agents completed successfully!")
            
            st.divider()
            
            # Show REAL structured results
            col1, col2, col3, col4 = st.columns(4)
            
            with col1:
                st.metric("Route", result.get("route", f"{origin}→{destination}"))
                st.caption("Flight Researcher")
            
            with col2:
                orig = result.get("original_price")
                disc = result.get("discounted_price")
                if orig and disc:
                    st.metric("Price", f"${disc:,.2f}", delta=f"-${result.get('savings', 0):,.2f}")
                elif disc:
                    st.metric("Price", f"${disc:,.2f}")
                else:
                    st.metric("Price", "N/A")
                st.caption("Price Analyst (10% off)")
            
            with col3:
                ref = result.get("booking_ref", "Pending")
                st.metric("Booking", ref)
                st.caption("Booking Specialist")
            
            with col4:
                st.metric("Status", "Notified" if ref != "Pending" else "Pending")
                st.caption("Notification Specialist")
            
            # Save booking if we have a reference
            if ref and ref != "Pending" and disc:
                if "ma_bookings" not in st.session_state:
                    st.session_state.ma_bookings = []
                st.session_state.ma_bookings.append({
                    "ref": ref,
                    "route": result.get("route", ""),
                    "date": travel_date,
                    "price": disc,
                })
            
            # Show raw output in expander
            with st.expander("View Full Agent Output"):
                st.text(result.get("raw", str(result)))

    # Agent info at bottom
    with st.expander("About the Multi-Agent System"):
        st.markdown("""
        | Step | Agent | Responsibility | Tool |
        |------|-------|----------------|------|
        | 1 | Flight Researcher | Searches available flights | `search_flight` |
        | 2 | Price Analyst | Finds cheapest + applies 10% discount | `calculate_discount` |
        | 3 | Booking Specialist | Confirms reservation + issues reference | `book_flight` |
        | 4 | Notification Specialist | Sends confirmation + activates alerts | `notify_user` |
        """)
        
# ══════════════════════════════════════════════════════════
# PAGE 4 — PRICE MONITOR
# ══════════════════════════════════════════════════════════
elif page == "Price Monitor":
    st.title("Price Monitor Dashboard")
    st.caption("Active monitors and recent alerts.")

    monitors_data = api_get(f"/api/v1/monitors?user_id={st.session_state.user_id}")
    monitors = monitors_data.get("monitors", [])

    m1, m2, m3 = st.columns(3)
    m1.metric("Active", len([m for m in monitors if m.get("status") == "active"]))
    m2.metric("Alerts", len([m for m in monitors if m.get("alert_sent")]))
    m3.metric("Total", len(monitors))

    st.divider()

    if not monitors:
        st.info("No monitors yet. Search and monitor a route from Flight Search.")
    else:
        for mon in monitors:
            status = mon.get("status", "unknown")
            alert = mon.get("alert_sent", False)
            label = f"{'🔔' if alert else '●'} {mon.get('booking_ref')} | {mon.get('route')} | ${mon.get('original_price', 0):,.2f}"
            with st.expander(label):
                c1, c2 = st.columns(2)
                c1.metric("Original", f"${mon.get('original_price', 0):,.2f}")
                c1.metric("Alert At", f"${mon.get('threshold_price', 0):,.2f}")
                c2.metric("Status", status.upper())
                c2.metric("Created", mon.get("created_at", "Unknown")[:10] if mon.get("created_at") else "?")
                if alert:
                    st.warning("Price drop alert sent for this route.")
                elif status == "active":
                    st.success("Monitoring active.")


# ══════════════════════════════════════════════════════════
# PAGE 5 — DOCUMENT Q&A
# ══════════════════════════════════════════════════════════
elif page == "Document Q&A":
    st.title("Document Q&A")
    st.caption("Upload PDFs and ask questions. Powered by RAG.")

    st.subheader("Upload Document")
    uploaded_file = st.file_uploader("Choose PDF", type="pdf", key="doc_uploader")

    if uploaded_file and st.button("Upload & Process", type="primary"):
        with st.spinner("Processing..."):
            files = {"file": (uploaded_file.name, uploaded_file.getvalue(), "application/pdf")}
            data = {"user_id": st.session_state.user_id}
            result = api_post("/api/v1/upload-document", data=data, files=files, timeout=120)

        if result.get("error"):
            st.error(result["error"])
        else:
            st.session_state.last_uploaded = uploaded_file.name
            st.success(result.get("message", "Processed!"))
            st.info(f"Pages: {result.get('pages', 0)} | Chunks: {result.get('chunks', 0)}")

    st.divider()
    st.subheader("Ask a Question")
    question = st.text_input("Question", placeholder="What is this document about?")

    if st.button("Ask", type="primary") and question:
        with st.spinner("Searching..."):
            result = api_post("/api/v1/ask-document", {"question": question, "user_id": st.session_state.user_id})
        st.session_state.last_doc_result = result

    if st.session_state.last_doc_result:
        r = st.session_state.last_doc_result
        st.markdown("### Answer")
        st.write(r.get("answer", "No answer."))
        sources = r.get("sources", [])
        if sources:
            st.caption("Sources:")
            for i, s in enumerate(sources, 1):
                fn = s.get("source", "?").split("/")[-1].split("\\")[-1]
                st.caption(f"{i}. {fn} (page {s.get('page', '?')})")


# ══════════════════════════════════════════════════════════
# PAGE 6 — PROFILE
# ══════════════════════════════════════════════════════════
elif page == "Profile":
    st.title("Profile & Booking History")

    profile = api_get(f"/api/v1/profile/{st.session_state.user_id}")
    if profile.get("error"):
        profile = {"name": "", "home_airport": "", "preferred_airline": "", "email": ""}

    st.subheader("Your Profile")
    c1, c2 = st.columns(2)
    with c1:
        name = st.text_input("Name", profile.get("name", ""))
        home = st.text_input("Home Airport", profile.get("home_airport", ""))
    with c2:
        airline = st.text_input("Preferred Airline", profile.get("preferred_airline", ""))
        email = st.text_input("Email", profile.get("email", ""))

    if st.button("Save Profile", type="primary"):
        resp = requests.put(
    f"{API_URL}/api/v1/profile/{st.session_state.user_id}",
    json={"name": name, "home_airport": home, "preferred_airline": airline, "email": email}
        )
        if resp.status_code != 200:
            st.error("Could not save profile.")
        else:
            st.success("Profile saved.")
    st.divider()
    st.subheader("Booking History")
    bookings_data = api_get(f"/api/v1/bookings/{st.session_state.user_id}")
    bookings = bookings_data.get("bookings", [])

    if not bookings:
        st.info("No bookings yet.")
    else:
        for b in bookings:
            ref = b.get("booking_reference", "N/A")
            with st.expander(f"{ref} | {b.get('route', '?')} | ${b.get('price', 0):,.2f}"):
                st.write(f"Date: {b.get('date', '?')}")
                st.write(f"Status: {b.get('status', 'CONFIRMED')}")