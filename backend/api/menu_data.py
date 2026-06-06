"""Menu/catalog builder for the UI (Plan 2.1).

Queries scripts_and_intents and returns a hierarchical structure:
  categories -> subcategories -> intents
"""

from collections import defaultdict

from db.repositories.intents_repo import list_intents
from intents.config import get_form_parameters


async def build_menu(team: str | None = None, region: str | None = None, env: str | None = None) -> dict:
    """Build the menu/catalog structure from enabled intents.

    Returns:
      {
        "categories": [
          {
            "category": "Samples",
            "subcategories": [
              {
                "subcategory": "Greetings",
                "intents": [
                  {"intent_id": "hello-py", "intent_name": "Hello Python", "intent_desc": "..."},
                  ...
                ]
              }
            ]
          },
          ...
        ]
      }

    Filters (team/region/env) are optional and may be used in future slices for
    RBAC or environment-specific catalog views. For now (Plan 2.1) they're ignored.
    """
    intents = await list_intents()

    # Group by category -> subcategory -> intents
    grouped: dict[str, dict[str, list[dict]]] = defaultdict(lambda: defaultdict(list))
    for intent in intents:
        parameters = intent.parameters or get_form_parameters(intent.intent_id)
        grouped[intent.category][intent.subcategory].append({
            "intent_id": intent.intent_id,
            "intent_name": intent.intent_name,
            "intent_desc": intent.intent_desc,
            "parameters": parameters,
        })

    # Build the final hierarchical structure
    categories = []
    for category, subcategories in sorted(grouped.items()):
        subcategory_list = []
        for subcategory, intent_list in sorted(subcategories.items()):
            subcategory_list.append({
                "subcategory": subcategory,
                "intents": intent_list,
            })
        categories.append({
            "category": category,
            "subcategories": subcategory_list,
        })

    return {"categories": categories}
