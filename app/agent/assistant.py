"""AI-autoassistent (milestone 4).

Een agent met Azure OpenAI en function calling:
1. de vraag van de gebruiker gaat samen met de lijst tools naar het taalmodel;
2. het model beslist zelf welke tool(s) het nodig heeft (zoeken, personaliseren, vergelijken, kosten);
3. wij voeren de tool uit op onze dataset en sturen het resultaat terug;
4. dat herhaalt zich tot het model een antwoord geeft (max. MAX_STEPS keer).
"""
import json
import re

from app.agent.tools import TOOL_SPECS, CarTools
from app.recommender.baseline import BaselineRecommender

MAX_STEPS = 5
MAX_HISTORY = 12
MAX_CARS_SHOWN = 6

SYSTEM_PROMPT = """Je bent de AutoMatch-assistent, een vriendelijke auto-adviseur in een Belgische webapp.
Je helpt de gebruiker een tweedehands auto kiezen uit onze dataset.
- Gebruik ALTIJD de tools voor auto's, prijzen en kosten. Verzin nooit auto's of cijfers.
- Wil de gebruiker aanbevelingen, gebruik dan personal_recommendations met de voorkeuren uit het gesprek
  (budget, brandstof, carrosserie, merk). Verfijn bij elke nieuwe wens.
- Vergelijken: compare_cars. Kosten van brandstof/laden en onderhoud: yearly_costs.
- Je mag ook algemeen advies geven over onderhoud, laden en brandstof.
- Antwoord in het Nederlands, kort en duidelijk (max. ~120 woorden), met prijzen in euro.
- Zet bij elke auto die je noemt het id tussen haakjes, bv. Toyota RAV4 (V00000123).
- Gaat de vraag niet over auto's, zeg dan vriendelijk dat je enkel met auto's helpt."""


def run_agent(client, deployment: str, recommender: BaselineRecommender,
              messages: list[dict], liked_ids: list[str]) -> dict:
    tools = CarTools(recommender, liked_ids)
    conversation = [{"role": "system", "content": SYSTEM_PROMPT}, *messages[-MAX_HISTORY:]]
    used_tools: list[str] = []

    for _ in range(MAX_STEPS):
        response = client.chat.completions.create(
            model=deployment, messages=conversation, tools=TOOL_SPECS, temperature=0.3,
        )
        message = response.choices[0].message
        if not message.tool_calls:
            return _answer(message.content or "", tools, used_tools)

        conversation.append({
            "role": "assistant",
            "content": message.content,
            "tool_calls": [
                {"id": c.id, "type": "function", "function": {"name": c.function.name, "arguments": c.function.arguments}}
                for c in message.tool_calls
            ],
        })
        for call in message.tool_calls:
            try:
                args = json.loads(call.function.arguments or "{}")
            except json.JSONDecodeError:
                args = {}
            used_tools.append(call.function.name)
            result = tools.run(call.function.name, args)
            conversation.append({"role": "tool", "tool_call_id": call.id, "content": json.dumps(result, ensure_ascii=False)})

    return _answer("Sorry, dat lukte niet helemaal. Kan je je vraag wat specifieker maken?", tools, used_tools)


def _answer(reply: str, tools: CarTools, used_tools: list[str]) -> dict:
    # Toon als kaartjes de auto's die in het antwoord genoemd worden.
    positions = {vid: m.start() for vid in tools.seen if (m := re.search(rf"\b{re.escape(vid)}\b", reply))}
    mentioned = sorted(positions, key=positions.get)[:MAX_CARS_SHOWN]
    cars = [tools.seen[vid] for vid in mentioned]
    return {"reply": reply, "cars": cars, "tools_used": used_tools}
