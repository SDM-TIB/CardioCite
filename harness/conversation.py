"""Web chat only. Plan a demonstration without granting the planner an answer channel."""
import asyncio
import json
import httpx
from agent.harness import config

from agent_prompt import PLAN

SOCIAL = {
    "thanks": ("Gern! Was möchtest du noch wissen?", "You’re welcome. What else would you like to explore?"),
    "greeting": ("Hallo! Was möchtest du heute über dein Herz wissen?", "Hi! What would you like to know about heart health today?"),
    "capabilities": ("Ich kann Empfehlungen vergleichen und dir die Originalseiten zeigen. Soll ich dich mit einem Beispiel überraschen?", "I can compare recommendations and show you the original pages. Want me to surprise you with an example?"),
    "clarify": ("Welches Thema soll ich für dich in den Herzleitlinien nachschlagen?", "What would you like me to look up in the cardiology guidelines?"),
}


def validate(plan):
    if not isinstance(plan, dict):
        return {}
    if plan.get("action") == "demo" and set(plan) == {"action", "question"}:
        q = plan["question"]
        if (isinstance(q, str) and 8 <= len(q) <= 220 and q.endswith("?")
                and q.count("?") == 1 and q.isprintable() and not any(x in q for x in "<>{}[]")):
            return {"example": q}
    if plan.get("action") == "social" and set(plan) == {"action", "kind", "language"}:
        pair = SOCIAL.get(str(plan["kind"]))
        if pair and plan["language"] in ("de", "en"):
            return {"social": pair[plan["language"] == "en"]}
    return {}


async def plan_chat(question, history, locale):
    from providers import complete
    data = {"language_hint": locale, "previous_questions": [t["answer"] if t.get("summary") else t.get("topic") or t["question"] for t in history], "message": question}
    try:
        async with asyncio.timeout(7):
            content = await complete(PLAN, json.dumps(data,ensure_ascii=False), 512, True)
            return validate(json.loads(content))
    except (TimeoutError, httpx.HTTPError, ValueError, TypeError, KeyError, IndexError, RecursionError):
        # A failed planner must not replace the original request or answer it.
        return {}
