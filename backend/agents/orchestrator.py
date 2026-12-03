import logging
import os
from enum import Enum
from typing import Dict, Any, List, Set, Optional
from pydantic import BaseModel, Field

from langchain_core.messages import (
    SystemMessage,
    HumanMessage,
    AIMessage,
    ToolMessage,
    BaseMessage
)
from langchain_google_genai import ChatGoogleGenerativeAI

from .prompts import (
    BASE_SYSTEM_PROMPT,
    COORDINATOR_PROMPT,
)
from .specialists import (
    CoordinatorAgent,
    NutritionistAgent,
    MenuSpecialistAgent,
    OrderTekkerAgent,
    ChefAdvisorAgent,
    FeedbackAgent,
    SommelierAgent,
    ReservationAgent,
)
from .tools import (
    search_menu,
    get_full_menu,
    get_nutritional_info,
    update_user_profile,
    get_cooking_tips,
    get_item_ratings,
    get_pairings,
    add_to_cart,
    view_cart,
    remove_from_cart,
    place_order,
    get_reservation_quote,
    book_table,
    check_table_availability,
    submit_rating,
)
from .memory import AgentMemory
from key_manager import KeyManager

logger = logging.getLogger(__name__)

HISTORY_MESSAGE_LIMIT = 12
MAX_TOOL_ITERATIONS = 6


class AgentType(str, Enum):
    NUTRITIONIST = "Nutritionist"
    MENU_SPECIALIST = "MenuSpecialist"
    ORDER_MANAGER = "OrderManager"
    CHEF_ADVISOR = "ChefAdvisor"
    SOMMELIER = "Sommelier"
    RESERVATIONIST = "Reservationist"
    FEEDBACK_AGENT = "FeedbackAgent"
    UNKNOWN = "Unknown"


class RouteDecision(BaseModel):
    agent: AgentType = Field(description="The designated specialist agent to handle the user's request.")
    reasoning: str = Field(description="Brief explanation of why this agent was selected.")


class AgentOrchestrator:

    # Global mapping of string names to callable tool functions
    TOOL_MAP = {
        "search_menu": search_menu,
        "get_full_menu": get_full_menu,
        "get_nutritional_info": get_nutritional_info,
        "update_user_profile": update_user_profile,
        "get_cooking_tips": get_cooking_tips,
        "get_item_ratings": get_item_ratings,
        "get_pairings": get_pairings,
        "add_to_cart": add_to_cart,
        "view_cart": view_cart,
        "remove_from_cart": remove_from_cart,
        "place_order": place_order,
        "get_reservation_quote": get_reservation_quote,
        "book_table": book_table,
        "check_table_availability": check_table_availability,
        "submit_rating": submit_rating,
    }

    # Strict tool access controls per specialist
    AGENT_TOOLS: Dict[str, Set[str]] = {
        AgentType.NUTRITIONIST.value: {
            "search_menu",
            "get_nutritional_info",
            "update_user_profile",
        },
        AgentType.MENU_SPECIALIST.value: {
            "search_menu",
            "get_full_menu",
            "get_nutritional_info",
            "get_cooking_tips",
            "get_item_ratings",
            "get_pairings",
        },
        AgentType.ORDER_MANAGER.value: {
            "search_menu",
            "get_full_menu",
            "add_to_cart",
            "view_cart",
            "remove_from_cart",
            "place_order",
        },
        AgentType.CHEF_ADVISOR.value: {
            "search_menu",
            "get_cooking_tips",
        },
        AgentType.SOMMELIER.value: {
            "search_menu",
            "get_pairings",
        },
        AgentType.RESERVATIONIST.value: {
            "get_reservation_quote",
            "check_table_availability",
            "book_table",
        },
        AgentType.FEEDBACK_AGENT.value: {
            "submit_rating",
            "get_item_ratings",
        },
    }

    def __init__(self, socketio=None):
        self.socketio = socketio
        self.key_manager = KeyManager()
        self.memory = AgentMemory()

        self.coordinator = CoordinatorAgent()
        self.agents = {
            AgentType.NUTRITIONIST.value: NutritionistAgent(),
            AgentType.MENU_SPECIALIST.value: MenuSpecialistAgent(),
            AgentType.ORDER_MANAGER.value: OrderTekkerAgent(),
            AgentType.CHEF_ADVISOR.value: ChefAdvisorAgent(),
            AgentType.FEEDBACK_AGENT.value: FeedbackAgent(),
            AgentType.SOMMELIER.value: SommelierAgent(),
            AgentType.RESERVATIONIST.value: ReservationAgent(),
        }

        self.llm = self._init_llm()
        self.last_prompt_debug: Dict[str, Any] = {}

    def _init_llm(self, api_key: str = None) -> ChatGoogleGenerativeAI:
        key = api_key or self.key_manager.get_current_key()
        return ChatGoogleGenerativeAI(
            model=os.environ.get("GEMINI_MODEL", "gemini-2.0-flash"),
            temperature=0.2,
            request_timeout=30,
            max_retries=1,
            google_api_key=key,
        )

    def _invoke_llm(self, messages: List[BaseMessage]) -> AIMessage:
        """
        Invoke the LLM, cycling through every API key in the pool on quota /
        rate-limit errors.  Raises only when all keys are exhausted.
        """
        last_exc: Exception = None
        for key in self.key_manager.iter_keys():
            try:
                self.llm = self._init_llm(api_key=key)
                result = self.llm.invoke(messages)
                self.key_manager.mark_success(key)
                return result
            except Exception as e:
                err = str(e).lower()
                retryable = any(k in err for k in ("quota", "429", "401", "timeout", "resource_exhausted", "rate"))
                if retryable:
                    logger.warning("Orchestrator LLM: key index %d quota/rate error, trying next. (%s)",
                                   self.key_manager._current_index, e)
                    last_exc = e
                    continue
                logger.error("LLM non-retryable error: %s", e)
                raise

        raise RuntimeError(
            f"All {self.key_manager.key_count()} Gemini key(s) exhausted. Last error: {last_exc}"
        )

    def _notify_frontend(self, agent_name: str, status: str) -> None:
        if not self.socketio:
            return
        try:
            self.socketio.emit(
                "agent_status",
                {"agent": agent_name, "status": status}
            )
        except Exception as e:
            logger.warning("SocketIO broadcast failed: %s", e)

    def _notify_tool(self, tool_name: str, status: str) -> None:
        """Emit a tool_progress event so the frontend can show what's happening."""
        if not self.socketio:
            return
        try:
            self.socketio.emit("tool_progress", {"tool": tool_name, "status": status})
        except Exception as e:
            logger.warning("SocketIO tool_progress failed: %s", e)

    def route_request(self, user_input: str, chat_history: List[BaseMessage], backend_context: str = "") -> str:
        """Determines which agent should handle the incoming user request."""
        system_prompt = f"{BASE_SYSTEM_PROMPT}\n\n{COORDINATOR_PROMPT}"
        if backend_context:
            system_prompt += f"\n\nCURRENT APPLICATION CONTEXT:\n{backend_context}"
        messages = [SystemMessage(content=system_prompt)]
        messages.extend(chat_history[-HISTORY_MESSAGE_LIMIT:])
        messages.append(HumanMessage(content=user_input))

        last_exc: Exception = None
        for key in self.key_manager.iter_keys():
            try:
                self.llm = self._init_llm(api_key=key)
                structured_llm = self.llm.with_structured_output(RouteDecision)
                decision: RouteDecision = structured_llm.invoke(messages)
                self.key_manager.mark_success(key)
                return decision.agent.value
            except Exception as e:
                err = str(e).lower()
                if any(t in err for t in ("quota", "429", "resource_exhausted", "rate")):
                    logger.warning("Coordinator routing: key quota hit, trying next. (%s)", e)
                    last_exc = e
                    continue
                logger.error("Coordinator routing failed: %s. Defaulting to MenuSpecialist.", e)
                return AgentType.MENU_SPECIALIST.value

        logger.error("All keys exhausted during routing (%s). Defaulting to MenuSpecialist.", last_exc)
        return AgentType.MENU_SPECIALIST.value

    def _build_system_prompt(self, agent_name: str, agent_instance: Any, backend_context: str = "", user_input: str = "") -> str:
        agent_specific_prompt = agent_instance.get_system_prompt()
        
        system_prompt = (
            f"{BASE_SYSTEM_PROMPT}\n\n"
            f"{agent_specific_prompt}\n\n"
            "GLOBAL FOOD PLANNING RULES:\n"
            "- Use realistic quantities for group, menu, and budget planning.\n"
            "- Show detailed calculations when working with totals or budgets.\n"
            "- Respect all dietary constraints and allergies mentioned in conversation context.\n\n"
            "DOMAIN GUARDRAIL:\n"
            "Only handle FeastMind restaurant-related workflows. Redirect out-of-scope requests politely."
        )

        if backend_context:
            system_prompt += f"\n\nCURRENT APPLICATION CONTEXT:\n{backend_context}"

        try:
            query = f"{agent_name}: {user_input}" if user_input else agent_name
            knowledge = self.memory.query_knowledge(query, n_results=4)
            if knowledge:
                system_prompt += f"\n\nRELEVANT KNOWLEDGE:\n{knowledge}"
        except Exception as e:
            logger.warning("Memory lookup failed for %s: %s", agent_name, e)

        return system_prompt

    def handle_request(
        self,
        user_input: str,
        chat_history: List[BaseMessage],
        agent_name: Optional[str] = None,
        backend_context: str = ""
    ) -> str:
        """Main orchestrator entry point to route and resolve user interactions."""
        if not agent_name or agent_name not in self.agents:
            agent_name = self.route_request(user_input, chat_history, backend_context)

        self._notify_frontend(agent_name, "working")
        agent_instance = self.agents[agent_name]

        # 1. Build prompt and tools
        system_prompt = self._build_system_prompt(agent_name, agent_instance, backend_context, user_input)
        allowed_tool_names = self.AGENT_TOOLS.get(agent_name, set())
        bound_tools = [self.TOOL_MAP[t] for t in allowed_tool_names if t in self.TOOL_MAP]

        messages: List[BaseMessage] = [SystemMessage(content=system_prompt)]
        messages.extend(chat_history[-HISTORY_MESSAGE_LIMIT:])
        messages.append(HumanMessage(content=user_input))

        def invoke_with_tools(msgs: List[BaseMessage]) -> AIMessage:
            """Invoke with bound tools, cycling through all API keys on quota errors."""
            last_exc: Exception = None
            for key in self.key_manager.iter_keys():
                try:
                    self.llm = self._init_llm(api_key=key)
                    model_with_tools = self.llm.bind_tools(bound_tools) if bound_tools else self.llm
                    result = model_with_tools.invoke(msgs)
                    self.key_manager.mark_success(key)
                    return result
                except Exception as e:
                    err = str(e).lower()
                    if any(t in err for t in ("quota", "429", "resource_exhausted", "rate")):
                        logger.warning("Agent %s: key quota hit, trying next key. (%s)", agent_name, e)
                        last_exc = e
                        continue
                    raise
            raise RuntimeError(
                f"All {self.key_manager.key_count()} Gemini key(s) exhausted for agent {agent_name}. "
                f"Last error: {last_exc}"
            )

        # 3. Model execution loop (supports tool call back-and-forth)
        response: AIMessage = invoke_with_tools(messages)
        messages.append(response)

        tool_iterations = 0
        while response.tool_calls and tool_iterations < MAX_TOOL_ITERATIONS:
            tool_iterations += 1
            for tool_call in response.tool_calls:
                t_name = tool_call["name"]
                t_args = tool_call["args"]
                t_id = tool_call["id"]

                if t_name not in allowed_tool_names or t_name not in self.TOOL_MAP:
                    logger.warning("Agent %s attempted illegal tool execution: %s", agent_name, t_name)
                    tool_result = f"Error: Tool '{t_name}' is unauthorized for this agent."
                else:
                    try:
                        logger.info("Executing Tool [%s] with args: %s", t_name, t_args)
                        self._notify_tool(t_name, "running")
                        tool_fn = self.TOOL_MAP[t_name]
                        tool_result = tool_fn.invoke(t_args) if hasattr(tool_fn, "invoke") else tool_fn(**t_args)
                        self._notify_tool(t_name, "done")
                    except Exception as e:
                        logger.exception("Error executing tool %s: %s", t_name, e)
                        self._notify_tool(t_name, "error")
                        tool_result = f"Execution error on tool '{t_name}': {str(e)}"

                messages.append(ToolMessage(content=str(tool_result), tool_call_id=t_id))

            response = invoke_with_tools(messages)
            messages.append(response)

        self._notify_frontend(agent_name, "completed")
        if response.tool_calls:
            logger.warning("Tool loop stopped after %s iterations", MAX_TOOL_ITERATIONS)
        # Gemini 3.x returns content as a list of typed blocks; extract plain text.
        content = response.content
        if isinstance(content, list):
            parts = [block.get("text", "") for block in content if isinstance(block, dict) and block.get("type") == "text"]
            return "\n".join(parts).strip() or str(content)
        return str(content)