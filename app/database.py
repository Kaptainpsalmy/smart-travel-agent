"""
SQLite database layer — replaces JSON files for production reliability.
Supports concurrent access and proper data integrity.
"""

import sqlite3
import os
from datetime import datetime
from typing import Optional, List, Dict, Any
from contextlib import contextmanager

DB_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "travel_agent.db")


def _ensure_db_dir():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)


@contextmanager
def get_db():
    """Get database connection with automatic cleanup."""
    _ensure_db_dir()
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row  # Return rows as dict-like objects
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db():
    """Create all tables if they don't exist."""
    with get_db() as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS profiles (
                user_id TEXT PRIMARY KEY,
                name TEXT DEFAULT '',
                home_airport TEXT DEFAULT '',
                preferred_airline TEXT DEFAULT '',
                email TEXT DEFAULT '',
                seat_preference TEXT DEFAULT '',
                created_at TEXT DEFAULT (datetime('now')),
                updated_at TEXT DEFAULT (datetime('now'))
            );

            CREATE TABLE IF NOT EXISTS bookings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                booking_reference TEXT UNIQUE NOT NULL,
                user_id TEXT NOT NULL,
                origin TEXT NOT NULL,
                destination TEXT NOT NULL,
                route TEXT NOT NULL,
                date TEXT NOT NULL,
                price REAL NOT NULL,
                status TEXT DEFAULT 'CONFIRMED',
                created_at TEXT DEFAULT (datetime('now')),
                FOREIGN KEY (user_id) REFERENCES profiles(user_id)
            );

            CREATE TABLE IF NOT EXISTS monitors (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                booking_reference TEXT UNIQUE NOT NULL,
                user_id TEXT NOT NULL,
                route TEXT NOT NULL,
                original_price REAL NOT NULL,
                threshold_price REAL NOT NULL,
                alert_sent INTEGER DEFAULT 0,
                status TEXT DEFAULT 'active',
                current_price REAL,
                created_at TEXT DEFAULT (datetime('now')),
                last_checked TEXT,
                FOREIGN KEY (user_id) REFERENCES profiles(user_id)
            );

            CREATE TABLE IF NOT EXISTS alerts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                booking_reference TEXT NOT NULL,
                user_id TEXT NOT NULL,
                old_price REAL NOT NULL,
                new_price REAL NOT NULL,
                savings REAL NOT NULL,
                drop_percent REAL NOT NULL,
                sent_at TEXT DEFAULT (datetime('now')),
                FOREIGN KEY (user_id) REFERENCES profiles(user_id)
            );

            CREATE TABLE IF NOT EXISTS summaries (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT NOT NULL,
                summary_text TEXT NOT NULL,
                key_facts TEXT,  -- JSON string for key facts dict
                created_at TEXT DEFAULT (datetime('now')),
                FOREIGN KEY (user_id) REFERENCES profiles(user_id)
            );

            CREATE INDEX IF NOT EXISTS idx_summaries_user ON summaries(user_id);
            CREATE INDEX IF NOT EXISTS idx_summaries_created ON summaries(created_at);
        """)
        print("Database initialized successfully.")


# ── Profile Operations ──────────────────────────────

def save_profile(user_id: str, data: Dict[str, Any]) -> None:
    with get_db() as conn:
        conn.execute(
            """INSERT INTO profiles (user_id, name, home_airport, preferred_airline, email, seat_preference)
               VALUES (?, ?, ?, ?, ?, ?)
               ON CONFLICT(user_id) DO UPDATE SET
               name=?, home_airport=?, preferred_airline=?, email=?, seat_preference=?,
               updated_at=datetime('now')""",
            (
                user_id,
                data.get("name", ""),
                data.get("home_airport", ""),
                data.get("preferred_airline", ""),
                data.get("email", ""),
                data.get("seat_preference", ""),
                # Update values
                data.get("name", ""),
                data.get("home_airport", ""),
                data.get("preferred_airline", ""),
                data.get("email", ""),
                data.get("seat_preference", ""),
            )
        )
def load_profile(user_id: str) -> Dict[str, Any]:
    with get_db() as conn:
        row = conn.execute(
            "SELECT * FROM profiles WHERE user_id = ?", (user_id,)
        ).fetchone()
        return dict(row) if row else {}


# ── Booking Operations ──────────────────────────────

def save_booking(data: Dict[str, Any]) -> Dict[str, Any]:
    with get_db() as conn:
        conn.execute("""
            INSERT INTO bookings (booking_reference, user_id, origin, destination, route, date, price, status)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            data["booking_reference"],
            data.get("user_id", "traveler"),
            data["origin"],
            data["destination"],
            data["route"],
            data["date"],
            data["price"],
            data.get("status", "CONFIRMED")
        ))
        return data


def get_bookings(user_id: str) -> List[Dict[str, Any]]:
    with get_db() as conn:
        rows = conn.execute(
            "SELECT * FROM bookings WHERE user_id = ? ORDER BY created_at DESC",
            (user_id,)
        ).fetchall()
        return [dict(row) for row in rows]


def get_booking(booking_reference: str) -> Optional[Dict[str, Any]]:
    with get_db() as conn:
        row = conn.execute(
            "SELECT * FROM bookings WHERE booking_reference = ?",
            (booking_reference,)
        ).fetchone()
        return dict(row) if row else None


# ── Monitor Operations ───────────────────────────────

def save_monitor(data: Dict[str, Any]) -> None:
    with get_db() as conn:
        conn.execute("""
            INSERT INTO monitors (booking_reference, user_id, route, original_price, threshold_price, status)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(booking_reference) DO UPDATE SET
                original_price = excluded.original_price,
                threshold_price = excluded.threshold_price,
                status = excluded.status
        """, (
            data["booking_reference"],
            data.get("user_id", "traveler"),
            data["route"],
            data["original_price"],
            data.get("threshold_price", data["original_price"] * 0.9),
            data.get("status", "active")
        ))


def get_monitors(user_id: str = None) -> List[Dict[str, Any]]:
    with get_db() as conn:
        if user_id:
            rows = conn.execute(
                "SELECT * FROM monitors WHERE user_id = ? ORDER BY created_at DESC",
                (user_id,)
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM monitors ORDER BY created_at DESC"
            ).fetchall()
        return [dict(row) for row in rows]


def update_monitor_price(booking_reference: str, current_price: float, alert_sent: bool = False) -> None:
    with get_db() as conn:
        conn.execute("""
            UPDATE monitors 
            SET current_price = ?, alert_sent = ?, last_checked = datetime('now')
            WHERE booking_reference = ?
        """, (current_price, int(alert_sent), booking_reference))


def get_monitor(booking_reference: str) -> Optional[Dict[str, Any]]:
    with get_db() as conn:
        row = conn.execute(
            "SELECT * FROM monitors WHERE booking_reference = ?",
            (booking_reference,)
        ).fetchone()
        return dict(row) if row else None


def update_monitor(
    booking_reference: str,
    current_price: float,
    alert_sent: bool = False,
    status: str = "active",
) -> None:
    with get_db() as conn:
        conn.execute("""
            UPDATE monitors
            SET current_price = ?, alert_sent = ?, status = ?, last_checked = datetime('now')
            WHERE booking_reference = ?
        """, (current_price, int(alert_sent), status, booking_reference))


# ── Alert Operations ─────────────────────────────────

def save_alert(data: Dict[str, Any]) -> None:
    with get_db() as conn:
        conn.execute("""
            INSERT INTO alerts (booking_reference, user_id, old_price, new_price, savings, drop_percent)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            data["booking_reference"],
            data.get("user_id", "traveler"),
            data["old_price"],
            data["new_price"],
            data["savings"],
            data["drop_percent"]
        ))


def get_alerts(user_id: str = None) -> List[Dict[str, Any]]:
    with get_db() as conn:
        if user_id:
            rows = conn.execute(
                "SELECT * FROM alerts WHERE user_id = ? ORDER BY sent_at DESC LIMIT 20",
                (user_id,)
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM alerts ORDER BY sent_at DESC LIMIT 20"
            ).fetchall()
        return [dict(row) for row in rows]


# ── Summary Operations ───────────────────────────────

def save_summary(user_id: str, summary_text: str, key_facts: Dict[str, Any]) -> None:
    import json
    with get_db() as conn:
        conn.execute("""
            INSERT INTO summaries (user_id, summary_text, key_facts)
            VALUES (?, ?, ?)
        """, (
            user_id,
            summary_text,
            json.dumps(key_facts)
        ))
        # Keep only last 10 summaries per user
        conn.execute("""
            DELETE FROM summaries
            WHERE user_id = ? AND id NOT IN (
                SELECT id FROM summaries
                WHERE user_id = ?
                ORDER BY created_at DESC
                LIMIT 10
            )
        """, (user_id, user_id))


def get_summaries(user_id: str, limit: int = 10) -> List[Dict[str, Any]]:
    import json
    with get_db() as conn:
        rows = conn.execute(
            "SELECT * FROM summaries WHERE user_id = ? ORDER BY created_at DESC LIMIT ?",
            (user_id, limit)
        ).fetchall()
        summaries = []
        for row in rows:
            summary = dict(row)
            try:
                summary["key_facts"] = json.loads(summary["key_facts"]) if summary["key_facts"] else {}
            except (json.JSONDecodeError, TypeError):
                summary["key_facts"] = {}
            summaries.append(summary)
        return summaries


def find_summary_by_booking_ref(user_id: str, booking_ref: str) -> Optional[Dict[str, Any]]:
    import json
    summaries = get_summaries(user_id, limit=100)  # Get more to search through
    for summary in summaries:
        if summary.get("key_facts", {}).get("booking_ref") == booking_ref:
            return summary
    return None


# ── Stats for Analytics ──────────────────────────────

def get_dashboard_stats(user_id: str = None) -> Dict[str, Any]:
    with get_db() as conn:
        base_filter = "WHERE user_id = ?" if user_id else ""
        params = (user_id,) if user_id else ()
        
        total_bookings = conn.execute(
            f"SELECT COUNT(*) as count FROM bookings {base_filter}", params
        ).fetchone()["count"]
        
        active_monitors = conn.execute(
            f"SELECT COUNT(*) as count FROM monitors {base_filter} AND status = 'active'", params
        ).fetchone()["count"]
        
        alerts_sent = conn.execute(
            f"SELECT COUNT(*) as count FROM alerts {base_filter}", params
        ).fetchone()["count"]
        
        total_savings = conn.execute(
            f"SELECT COALESCE(SUM(savings), 0) as total FROM alerts {base_filter}", params
        ).fetchone()["total"]
        
        recent_bookings = conn.execute(
            f"SELECT * FROM bookings {base_filter} ORDER BY created_at DESC LIMIT 5", params
        ).fetchall()
        
        return {
            "total_bookings": total_bookings,
            "active_monitors": active_monitors,
            "alerts_sent": alerts_sent,
            "total_savings": round(total_savings, 2),
            "recent_bookings": [dict(b) for b in recent_bookings]
        }