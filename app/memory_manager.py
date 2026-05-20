import json
from datetime import datetime
from typing import Dict, Any, List, Optional
from app import database as db
from app.storage import sanitize_token

class MemoryManager:
    """
    Manages long-term memory for the agent.
    Stores user profiles and conversation summaries in JSON files.
    """
    
    def __init__(self, user_id: str = "default_user"):
        """
        Sets up memory for a specific user.
        
        Args:
            user_id: Unique identifier for the user (email, phone, or name)
        """
        self.user_id = sanitize_token(user_id, default="traveler")
    
    # ========== PROFILE MEMORY ==========
    
    def load_profile(self) -> Dict[str, Any]:
        """
        Loads the user's profile from the database.
        
        Returns:
            Dictionary with profile data, or empty dict if new user
        """
        return db.load_profile(self.user_id)
    
    def save_profile(self, profile_data: Dict[str, Any]) -> None:
        """
        Saves the user's profile to the database.
        
        Args:
            profile_data: Dictionary containing user preferences
        """
        db.save_profile(self.user_id, profile_data)
    
    def update_profile(self, key: str, value: Any) -> None:
        """
        Updates a single field in the user's profile.
        
        Args:
            key: Field name to update (e.g., "preferred_airline")
            value: New value
        """
        profile = self.load_profile()
        profile[key] = value
        self.save_profile(profile)
    
    # ========== CONVERSATION SUMMARY MEMORY ==========
    
    def save_summary(self, summary_text: str, key_facts: Dict[str, Any]) -> None:
        """
        Saves a conversation summary to the database.
        
        Args:
            summary_text: Natural language summary of what happened
            key_facts: Important facts extracted (booking_ref, route, etc.)
        """
        db.save_summary(self.user_id, summary_text, key_facts)
    
    def load_summaries(self) -> List[Dict[str, Any]]:
        """
        Loads all conversation summaries for this user from the database.
        
        Returns:
            List of summary dictionaries (most recent first)
        """
        summaries = db.get_summaries(self.user_id)
        # Convert database format to expected format
        return [{
            "timestamp": s["created_at"],
            "summary": s["summary_text"],
            "key_facts": s["key_facts"]
        } for s in summaries]
    
    def get_recent_summaries(self, count: int = 3) -> List[Dict[str, Any]]:
        """
        Gets the most recent conversation summaries.
        
        Args:
            count: Number of recent summaries to return
            
        Returns:
            List of recent summaries (up to count)
        """
        summaries = self.load_summaries()
        return summaries[-count:] if summaries else []
    
    def find_booking_by_reference(self, booking_ref: str) -> Optional[Dict[str, Any]]:
        """
        Searches summaries for a specific booking reference.
        
        Args:
            booking_ref: Booking reference to find
            
        Returns:
            Summary containing that booking, or None
        """
        summary = db.find_summary_by_booking_ref(self.user_id, booking_ref)
        if summary:
            return {
                "timestamp": summary["created_at"],
                "summary": summary["summary_text"],
                "key_facts": summary["key_facts"]
            }
        return None
    
    # ========== HELPER METHODS ==========
    
    def get_context_for_llm(self) -> str:
        """
        Creates a context string to include in LLM prompt.
        This gives the AI awareness of user history.
        
        Returns:
            String with user profile and recent activity
        """
        profile = self.load_profile()
        recent = self.get_recent_summaries(3)
        
        context_parts = []
        
        # Add profile info if exists
        if profile:
            context_parts.append("USER PROFILE:")
            if "name" in profile:
                context_parts.append(f"- Name: {profile['name']}")
            if "home_airport" in profile:
                context_parts.append(f"- Home airport: {profile['home_airport']}")
            if "preferred_airline" in profile:
                context_parts.append(f"- Preferred airline: {profile['preferred_airline']}")
            if "seat_preference" in profile:
                context_parts.append(f"- Seat preference: {profile['seat_preference']}")
        
        # Add recent activity
        if recent:
            context_parts.append("\nRECENT ACTIVITY:")
            for i, summary in enumerate(recent, 1):
                context_parts.append(f"{i}. {summary['summary']}")
        
        return "\n".join(context_parts) if context_parts else "No previous history."
    
    def extract_preferences_from_conversation(self, user_input: str, ai_response: str) -> Dict[str, str]:
        """
        Placeholder for preference extraction.
        In production, you'd use LLM to extract preferences.
        
        For now, returns empty dict (we'll add LLM extraction later).
        """
        return {}

    # ========== BOOKING HISTORY ==========

    def load_bookings(self) -> List[Dict[str, Any]]:
        return db.get_bookings(self.user_id)

    def save_booking(self, booking_data: Dict[str, Any]) -> Dict[str, Any]:
        payload = dict(booking_data)
        db.save_booking(payload)
        return payload

    def find_booking_record(self, booking_reference: str) -> Optional[Dict[str, Any]]:
        return db.get_booking(booking_reference)
