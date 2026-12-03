"""Compatibility adapter used by the Flask application.

The original application called LangGraphOrchestrator while the specialist
orchestrator implementation lives in orchestrator.py. This adapter preserves
the Flask API and gives the project one actual orchestration path.
"""
from .orchestrator import AgentOrchestrator

class LangGraphOrchestrator:
    def __init__(self, socketio=None):
        self.core = AgentOrchestrator(socketio=socketio)
        self.last_prompt_debug = {}

    def route_request(self, user_input, chat_history, backend_context=""):
        agent = self.core.route_request(user_input, chat_history)
        result = self.core.handle_request(
            user_input,
            chat_history,
            agent_name=agent,
            backend_context=backend_context,
        )
        self.last_prompt_debug = getattr(self.core, "last_prompt_debug", {})
        return result
