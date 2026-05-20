from app.tools import tools, search_flight, get_weather, calculate_discount
from app.config import llm
from langchain_core.messages import HumanMessage, AIMessage, SystemMessage
import json

llm_with_tools = llm.bind_tools(tools)


def run_agent(query: str, chat_history: list = None, user_profile: dict = None) -> dict:
    """
    Run the travel agent on a user query.
    Returns structured result with answer and tool info.
    
    Args:
        query: User's question
        chat_history: Previous messages (optional)
        user_profile: User profile data (optional)
    
    Returns:
        dict with: answer, tool_used, tool_result, chat_history
    """
    if chat_history is None:
        chat_history = []
    
    # Add user query to history
    chat_history.append(HumanMessage(content=query))
    
    # Add user context if available
    if user_profile:
        context = "User profile:\n" + "\n".join([f"- {k}: {v}" for k, v in user_profile.items()])
        messages = [SystemMessage(content=context)] + chat_history
    else:
        messages = chat_history
    
    # Get LLM response
    response = llm_with_tools.invoke(messages)
    
    result = {
        "answer": "",
        "tool_used": None,
        "tool_result": None,
        "chat_history": chat_history
    }
    
    # Check if LLM wants to use a tool
    if hasattr(response, 'tool_calls') and response.tool_calls:
        for tool_call in response.tool_calls:
            tool_name = tool_call.get("name")
            tool_input = tool_call.get("args", {})
            
            # Execute the tool
            if tool_name == "search_flight":
                raw = search_flight.invoke(tool_input)
            elif tool_name == "get_weather":
                if isinstance(tool_input, str):
                    city = tool_input
                elif isinstance(tool_input, dict):
                    city = tool_input.get("city", tool_input.get("location", list(tool_input.values())[0] if tool_input else ""))
                else:
                    city = str(tool_input)
                raw = get_weather.invoke(city)
            elif tool_name == "compare_prices":
                raw = tool_input  # handled differently
            elif tool_name == "calculate_discount":
                raw = calculate_discount.invoke(tool_input)
            else:
                # Try generic invoke
                for t in tools:
                    if t.name == tool_name:
                        raw = t.invoke(tool_input)
                        break
                else:
                    raw = f"Tool {tool_name} not found"
            
            result["tool_used"] = tool_name
            result["tool_result"] = raw
            
            # Get LLM to explain the result
            import json
            result_str = json.dumps(raw) if isinstance(raw, dict) else str(raw)
            follow_up = HumanMessage(content=f"Tool result: {result_str}\nExplain this to the user clearly.")
            final = llm.invoke(chat_history + [follow_up])
            result["answer"] = final.content
            
    else:
        result["answer"] = response.content
    
    chat_history.append(AIMessage(content=result["answer"]))
    result["chat_history"] = chat_history
    
    return result