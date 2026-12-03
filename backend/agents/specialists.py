"""Specialist agent definitions for DineSmartAI."""
from datetime import datetime
from .prompts import SPECIALISTS, get_agent_prompt, AgentPersona

class BaseAgent:
    def __init__(self, name, role, description, key=None, persona=None):
        self.name = name
        self.role = role
        self.description = description
        self.key = key or name
        self.persona = persona

    def get_system_prompt(self):
        if self.persona:
            return get_agent_prompt(self.persona)
        return SPECIALISTS.get(self.key, "Handle the request using verified application data.")

class NutritionistAgent(BaseAgent):
    def __init__(self):
        super().__init__(
            "Dr. Basil", 
            "Nutritionist", 
            "Analyzes dietary requirements and health goals.", 
            key="Nutritionist",
            persona="Nutritionist"
        )

class MenuSpecialistAgent(BaseAgent):
    def __init__(self):
        super().__init__(
            "Chef Savour", 
            "Menu Specialist", 
            "Expert on the menu, ingredients, and matching flavors.", 
            key="MenuSpecialist",
            persona="MenuSpecialist"
        )

class OrderTekkerAgent(BaseAgent):
    def __init__(self):
        super().__init__(
            "Turbo", 
            "Order Manager", 
            "Efficiently handles cart management and checkout.", 
            key="OrderManager",
            persona="OrderManager"
        )

class ChefAdvisorAgent(BaseAgent):
    def __init__(self):
        super().__init__(
            "Chef Arjun", 
            "Chef Advisor", 
            "Provides cooking tips, preparation methods, and culinary secrets.", 
            key="ChefAdvisor",
            persona="ChefAdvisor"
        )

class FeedbackAgent(BaseAgent):
    def __init__(self):
        super().__init__(
            "Priya", 
            "Feedback Manager", 
            "Handles ratings, reviews, and customer feedback.", 
            key="FeedbackAgent",
            persona="FeedbackAgent"
        )

class SommelierAgent(BaseAgent):
    def __init__(self):
        super().__init__(
            "Sommelier", 
            "Pairing Specialist", 
            "Expert in drink pairings and flavor complements.", 
            key="Sommelier",
            persona="Sommelier"
        )

class ReservationAgent(BaseAgent):
    def __init__(self):
        super().__init__(
            "Reservationist", 
            "Booking Manager", 
            "Handles table reservations and scheduling.", 
            key="Reservationist",
            persona="Reservationist"
        )

class CoordinatorAgent(BaseAgent):
    def __init__(self):
        super().__init__(
            "Coordinator", 
            "Orchestrator", 
            "Routes user requests to the right specialist.",
            key="Coordinator"
        )
    
    def get_system_prompt(self):
        # Coordinator uses BASE_SYSTEM_PROMPT + COORDINATOR_PROMPT
        from .prompts import BASE_SYSTEM_PROMPT, COORDINATOR_PROMPT
        return f"{BASE_SYSTEM_PROMPT}\n\n{COORDINATOR_PROMPT}"
