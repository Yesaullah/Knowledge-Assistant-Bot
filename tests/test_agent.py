"""Exercise the agent loop with scripted decisions and MCP responses."""

import json
from copy import deepcopy
from unittest.mock import AsyncMock

import pytest
from mcp.types import CallToolResult, TextContent, Tool

from client.agent import MAX_ITERATIONS, NO_EVIDENCE, render_answer, run_agent


@pytest.fixture
def search():
    return Tool(name="search", input_schema={
        "type": "object",
        "properties": {"query": {"type": "string"}, "top_k": {"type": "integer"}},
        "required": ["query"],
    })


def tool_call(name="search", **arguments):
    return {"tool": name, "arguments": arguments}


def action(*calls):
    return json.dumps(calls[0] if len(calls) == 1 else calls)


def final(*passages, unconfirmed=()):
    return json.dumps({"answer": {"passages": passages, "unconfirmed": unconfirmed}})


def result(text="Flat White - $4.00", *, is_error=False):
    return CallToolResult(
        is_error=is_error,
        content=[TextContent(type="text", text=text)],
    )


PRICE_HIT = "[1] source: menu_drinks.txt (distance: 0.20)\nFlat White - $4.00"
PRICE_ANSWER = "Flat White - $4.00\n[menu_drinks.txt]"
DRAFT = json.dumps({"answer": "Unverified draft."})


class ScriptedModel:
    def __init__(self, *decisions):
        self.decisions = iter(decisions)
        self.histories = []
        self.output_schema = None

    async def __call__(self, *, messages, format):
        self.histories.append(deepcopy(messages))
        self.output_schema = format
        return next(self.decisions)


@pytest.mark.parametrize(("calls", "feedback"), [
    ((tool_call("guess", query="flat white"),), "Unknown tool"),
    ((tool_call(top_k=1),), "'query' is a required property"),
    ((tool_call(query=["flat white"]),), "Invalid arguments at query"),
    ((tool_call(query="flat white", top_k=True),), "Invalid arguments at top_k"),
    ((tool_call(query="flat white"), tool_call(query="menu")), "Return one JSON tool action"),
])
async def test_invalid_actions_are_not_executed_and_the_agent_can_recover(search, calls, feedback):
    session = AsyncMock()
    session.call_tool.return_value = result(PRICE_HIT)
    model = ScriptedModel(action(*calls), action(tool_call(query="flat white")), DRAFT, final("E1"))

    outcome = await run_agent("How much is a flat white?", session, [search], model)

    assert outcome.complete and outcome.iterations == 4
    assert feedback in model.histories[1][-1]["content"]
    session.call_tool.assert_awaited_once_with("search", {"query": "flat white"})


@pytest.mark.parametrize(("malformed", "feedback"), [
    (action({"tool": "search", "arguments": "flat white"}), "must be a JSON object"),
    ('{"tool":', "Return one JSON tool action"),
])
async def test_malformed_decisions_consume_an_iteration(search, malformed, feedback):
    session = AsyncMock()
    session.call_tool.return_value = result(PRICE_HIT)
    model = ScriptedModel(malformed, action(tool_call(query="flat white")), DRAFT, final("E1"))

    outcome = await run_agent("How much is a flat white?", session, [search], model)

    assert outcome.complete and outcome.iterations == 4
    assert feedback in model.histories[1][-1]["content"]
    session.call_tool.assert_awaited_once_with("search", {"query": "flat white"})


@pytest.mark.parametrize("failure", [
    result("Chroma query failed", is_error=True),
    RuntimeError("MCP connection failed"),
])
async def test_tool_errors_become_observations_and_agent_can_retry(search, failure):
    session = AsyncMock()
    session.call_tool.side_effect = [failure, result(PRICE_HIT)]
    model = ScriptedModel(
        action(tool_call(query="flat white")),
        action(tool_call(query="flat white")),
        DRAFT,
        final("E1"),
    )

    outcome = await run_agent("How much is a flat white?", session, [search], model)

    assert outcome.complete and outcome.iterations == 4
    assert model.histories[1][-1]["content"].startswith("MCP observation (error):\n")
    assert "failed" in model.histories[1][-1]["content"]
    assert session.call_tool.await_count == 2


@pytest.mark.parametrize(("requested", "call_count"), [
    (tool_call(query="flat white"), 1),
    (tool_call("unknown"), 0),
])
async def test_repeated_valid_or_invalid_calls_stop_at_eight(search, requested, call_count):
    session = AsyncMock()
    session.call_tool.return_value = result(PRICE_HIT)
    model = ScriptedModel(*[action(requested)] * MAX_ITERATIONS)

    outcome = await run_agent("How much is a flat white?", session, [search], model)

    assert not outcome.complete
    assert outcome.iterations == len(model.histories) == MAX_ITERATIONS
    assert "8-iteration limit" in outcome.answer
    assert session.call_tool.await_count == call_count
    if call_count:
        assert all(
            "already succeeded" in history[-1]["content"]
            for history in model.histories[2:]
        )


async def test_answer_stops_after_one_tool_and_history_includes_action_and_observation(search):
    session = AsyncMock()
    session.call_tool.return_value = result(PRICE_HIT)
    requested = tool_call(query="flat white", top_k=1)
    model = ScriptedModel(action(requested), DRAFT, final("E1"))

    outcome = await run_agent("How much is a flat white?", session, [search], model)

    assert outcome.complete and outcome.iterations == 3
    assert outcome.answer == PRICE_ANSWER
    model_arguments = model.output_schema["anyOf"][0]["properties"]["arguments"]
    assert model_arguments == search.input_schema
    assert model.histories[1][:2] == model.histories[0]
    assert json.loads(model.histories[1][2]["content"]) == requested
    observation = model.histories[1][3]
    assert observation["role"] == "user"
    assert observation["content"].startswith(
        f"MCP observation (ok):\n{PRICE_HIT}"
    )
    review_context = model.histories[2][-1]["content"]
    assert "Original question: How much is a flat white?" in review_context
    assert "E1 [menu_drinks.txt]" in review_context
    assert "Unverified draft." not in str(model.histories[2])
    session.call_tool.assert_awaited_once_with("search", {"query": "flat white", "top_k": 1})


async def test_final_answers_require_lookup_and_passages_from_successful_results(search):
    session = AsyncMock()
    session.call_tool.side_effect = [
        result("[1] source: fake.txt (distance: 0.10)\nAn error.", is_error=True),
        result(PRICE_HIT),
    ]
    model = ScriptedModel(
        final("E1"),
        action(tool_call(query="flat white")),
        action(tool_call(query="flat white price")),
        DRAFT,
        final("E2"),
        final("E1"),
    )

    outcome = await run_agent("How much is a flat white?", session, [search], model)

    assert outcome.complete and outcome.iterations == 6
    assert outcome.answer == PRICE_ANSWER
    assert "select only observed passage IDs" in model.histories[5][-1]["content"]


async def test_can_report_no_evidence_after_a_successful_lookup(search):
    session = AsyncMock()
    session.call_tool.return_value = result("No matching passages were found.")
    model = ScriptedModel(action(tool_call(query="gift cards")), DRAFT, final())

    outcome = await run_agent("Do you sell gift cards?", session, [search], model)

    assert outcome.complete and outcome.iterations == 3
    assert outcome.answer == NO_EVIDENCE


async def test_final_keeps_verbatim_passage_and_marks_unconfirmed_detail(search):
    section = "ANIMALS\n\nDogs are welcome on the terrace. Assistance animals are welcome anywhere."
    session = AsyncMock()
    session.call_tool.return_value = result(f"[1] source: faq.txt (distance: 0.16)\n{section}")
    detail = "Whether pet cats are allowed on the terrace."
    carrier_detail = "Whether cats must stay in a carrier."
    source_commentary = (
        "The source passage for the animal admission rule is not explicitly specified, "
        "and the visitor's named animal is not mentioned."
    )
    model = ScriptedModel(
        action(tool_call(query="terrace animals")),
        DRAFT,
        final("E1", unconfirmed=[
            source_commentary,
            "Which source passage states the policy?",
            "The café's specific cross-contact warning for the visitor's pet is not explicitly stated.",
            "The café's policy on animal admission is stated, but the pet's details are not provided.",
            "Whether the café has a specific cross-contact warning for the visitor's pet.",
            "Whether the café's policy on animal admission omits the visitor's pet.",
            "Whether cats face a specific cross-contact risk.",
            detail,
            carrier_detail,
        ]),
    )

    outcome = await run_agent(
        "Can I bring my cat to the terrace, and would I need a carrier?", session, [search], model
    )

    assert outcome.answer == (
        f"{section}\n[faq.txt]\n\nUnconfirmed in the retrieved documents:"
        f"\n- {detail}\n- {carrier_detail}"
    )


def test_final_keeps_policy_menu_and_allergy_qualifications_even_if_model_omits_them():
    evidence = {
        "E1": ("faq.txt", "ANIMALS\n\nDogs are welcome on the terrace."),
        "E2": ("menu_food.txt", "ALL DAY PLATES\n\nMushroom toast."),
        "E3": ("menu_food.txt", "SANDWICHES\n\nEgg salad on milk bread."),
        "E4": ("menu_food.txt", "PASTRY CASE\n\nAlmond croissant."),
        "E5": ("allergens.txt", "NUTS\n\nPastries share a surface and may contain traces."),
        "E6": ("allergens.txt", "A NOTE ON THE KITCHEN\n\nOne shared preparation surface."),
    }
    question = "Can I visit the patio with my rabbit? What food options and allergies should I consider?"
    decision = {"passages": ["E2"], "unconfirmed": [
        "What food options are available for the visitor's rabbit?",
        "Whether there are additional warnings about allergies for pets.",
    ]}

    answer = render_answer(decision, evidence, question)

    for source, text in evidence.values():
        assert f"{text}\n[{source}]" in answer
    assert answer.partition("Unconfirmed in the retrieved documents:\n")[2] == (
        "- Whether pet rabbits are allowed on the terrace."
    )
    assert render_answer(decision, {**evidence, "E6": ("allergens.txt", "Other notes")}, question) is None
