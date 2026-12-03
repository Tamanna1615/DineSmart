# DineSmart AI

## Overview
DineSmart AI is an intelligent, automated chatbot system that manages dine-in bookings with budget considerations, recommends appropriate food options within constraints, and streamlines the entire reservation and ordering process in a practical, user-friendly, and implementable manner.

## Problem Statement
Existing restaurant reservation and food ordering systems lack the ability to process complex, multi-constraint requests in an automated and conversational manner. Most systems handle table reservations and food selection as separate processes, without considering important factors such as overall budget limits, group size, customized menu combinations, and real-time availability in an integrated workflow. This separation forces customers to manually plan menus, estimate costs, and coordinate details with restaurant staff, leading to inefficiencies, longer response times, and reduced customer satisfaction.

Additionally, many small and medium-sized restaurants do not have advanced digital systems capable of managing structured conversational inputs that involve financial constraints and event-based requirements. The absence of such systems limits operational efficiency and prevents restaurants from delivering a fully personalized experience.

## LangGraph-style Agentic Workflow (Implemented)

The `DineSmart AI` system now includes a modular agentic pipeline in `backend/smartdine_workflow.py` and an endpoint in `backend/app.py`:

- Input: user text via `POST /chat` (JSON: `{ message: string, user_name?: string }`)
- Orchestrator: `orchestrate_chat()` handles intent detection+entity extraction
- LLM-Agent: `run_llm_agent()` routes to reservation and ordering agents
- Tools: `check_table_availability()`, `book_table()`, `recommend_menu()`
- Output: structured JSON response with final bot message and details

### Example payload

- Input: `Book table for 4 tomorrow at 19:30 with budget 120`
- Output: reservation confirmation + menu recommendation under budget (auto-calculated)

## How to run

1. Backend: `cd backend && python app.py`
2. Frontend: `cd frontend && npm install && npm run dev`
3. In frontend UI, enter natural language request and tap `Send`

### Gemini API setup

- Set `GEMINI_API_KEY` in your environment (your Gemini/Google Cloud API key).
- Optional: set `GEMINI_API_URL` for an alternate Gemini endpoint.
- `smartdine_workflow.py` retries up to 3 times if Gemini calls fail.

This satisfies your architecture goals: requirement analysis, modular components, NLP rule-based extraction, budget-aware recommendations, availability checks, and confirmation output.  
