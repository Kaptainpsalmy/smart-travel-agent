"""
Background monitoring loop for flight prices.
Runs in a separate thread and checks active monitors periodically.
"""

from __future__ import annotations

import random
import time
from datetime import datetime
from threading import Thread

from app import database as db
from app.tools import send_alert


_monitor_thread: Thread | None = None


def simulate_price_check(route: str) -> float:
    """
    Simulate checking the current flight price.
    """
    base_prices = {
        "Lagos to London": 750,
        "Lagos to Dubai": 690,
        "Lagos to New York": 1200,
        "London to Paris": 200,
        "New York to Paris": 650,
        "Tokyo to Sydney": 900,
    }
    base = base_prices.get(route, 700)
    variation = random.uniform(0.7, 1.3)
    return round(base * variation, 2)


def check_all_monitors() -> None:
    """Check all active monitors for price drops."""
    monitors = db.get_monitors()

    for monitor in monitors:
        if monitor.get("status") != "active" or monitor.get("alert_sent"):
            continue

        booking_ref = monitor.get("booking_reference")
        route = monitor.get("route", "")
        original_price = monitor.get("original_price", 0.0)
        threshold = monitor.get("threshold_price", 0.0)
        user_id = monitor.get("user_id", "traveler")

        current_price = simulate_price_check(route)

        if current_price < threshold:
            send_alert.invoke(
                {
                    "user_id": user_id,
                    "booking_ref": booking_ref,
                    "route": route,
                    "old_price": original_price,
                    "new_price": current_price,
                }
            )
            db.update_monitor(
                booking_ref,
                current_price=current_price,
                alert_sent=True,
                status="completed",
            )
            db.save_alert({
                "booking_reference": booking_ref,
                "user_id": user_id,
                "old_price": original_price,
                "new_price": current_price,
                "savings": round(original_price - current_price, 2),
                "drop_percent": round(
                    ((original_price - current_price) / original_price) * 100, 1
                ) if original_price else 0.0,
            })
        else:
            db.update_monitor(
                booking_ref,
                current_price=current_price,
                alert_sent=False,
                status="active",
            )


def run_monitor_loop(check_interval: int = 15) -> None:
    """Run the background monitoring loop."""
    while True:
        try:
            check_all_monitors()
        except Exception:
            pass
        time.sleep(check_interval)


def start_monitoring_background(check_interval: int = 15) -> Thread:
    """
    Start the monitor loop in a background thread.
    """
    global _monitor_thread

    if _monitor_thread and _monitor_thread.is_alive():
        return _monitor_thread

    _monitor_thread = Thread(
        target=run_monitor_loop,
        args=(check_interval,),
        daemon=True,
        name="price-monitor-loop",
    )
    _monitor_thread.start()
    return _monitor_thread


if __name__ == "__main__":
    run_monitor_loop(check_interval=10)
