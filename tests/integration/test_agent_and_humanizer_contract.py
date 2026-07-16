import json
from pathlib import Path
from xml.etree import ElementTree


REPO_ROOT = Path(__file__).parents[2]


def _parse_repo_xml(relative_path: str) -> ElementTree.Element:
    return ElementTree.parse(REPO_ROOT / relative_path).getroot()


def test_agents_routes_english_report_text_through_humanizer() -> None:
    text = (REPO_ROOT / "AGENTS.md").read_text(encoding="utf-8")
    assert "<agent_instructions>" in text
    assert "<required_skill>humanizer</required_skill>" in text
    assert "<pronoun_policy" in text
    assert "<paper_ingestion_policy" in text


def test_humanizer_pin_is_exact() -> None:
    payload = json.loads(
        (REPO_ROOT / "references/humanizer-pin.json").read_text(encoding="utf-8")
    )
    assert payload == {
        "repository": "https://github.com/blader/humanizer.git",
        "version": "2.8.2",
        "commit": "1b48564898e999219882660237fde01bf4843a0f",
        "license": "MIT",
    }


def test_agents_routing_scope_is_narrative_only() -> None:
    root = _parse_repo_xml("AGENTS.md")
    assert root.tag == "agent_instructions"

    route = root.find("./skill_routing/route")
    assert route is not None
    assert route.get("language") == "English"
    assert route.get("content") == "final-report-narrative"
    assert {
        node.text for node in route.findall("./included_operations/operation")
    } == {"create", "rewrite", "repair", "review"}
    assert {
        node.text for node in route.findall("./excluded_artifacts/artifact")
    } == {
        "Python",
        "Typst",
        "JSON keys",
        "schema IDs",
        "fact IDs",
        "hashes",
        "paths",
        "control fields",
    }


def test_agents_treats_humanizer_output_as_a_candidate() -> None:
    root = _parse_repo_xml("AGENTS.md")
    candidate = root.find("./skill_routing/route/output_contract")
    assert candidate is not None
    assert candidate.get("status") == "candidate"
    assert {
        node.text for node in candidate.findall("./required_validation/check")
    } == {
        "language",
        "pronouns",
        "dates-and-times",
        "organizations",
        "quantities",
        "facts-and-fact-ids",
        "schema",
    }


def test_agents_forbids_all_person_pronouns_and_limits_paper_ingestion() -> None:
    root = _parse_repo_xml("AGENTS.md")
    pronouns = root.find("./pronoun_policy")
    papers = root.find("./paper_ingestion_policy")

    assert pronouns is not None
    assert pronouns.get("scope") == "all-person-pronouns"
    assert pronouns.get("action") == "forbid"
    assert papers is not None
    assert papers.get("authority") == "frozen-approved-facts-only"
    assert papers.get("source_metadata") == "forbid"
    assert papers.get("invented_support") == "forbid"


def test_agents_does_not_add_an_independent_llm17_call() -> None:
    root = _parse_repo_xml("AGENTS.md")
    runtime = root.find("./runtime_model_policy")
    assert runtime is not None
    assert runtime.get("add_independent_llm17_call") == "false"
    assert runtime.get("task_scope") == "routing-and-policy-only"


def test_project_humanizer_override_is_strict_and_structure_preserving() -> None:
    root = _parse_repo_xml("assets/prompts/common/humanizer-policy.xml")
    assert root.tag == "humanizer_policy"
    assert root.get("mode") == "project-override"

    assert {
        node.get("category") for node in root.findall("./forbidden/change")
    } == {
        "personality",
        "opinion",
        "humor",
        "person-pronouns",
        "invented-facts",
        "invented-examples",
        "invented-dates",
        "invented-times",
        "additional-organizations",
        "source-metadata",
        "quantity-change",
    }
    assert {
        node.get("category") for node in root.findall("./preserve/item")
    } == {
        "structure",
        "names",
        "organizations",
        "units",
        "identifiers",
        "fact-ids",
    }


def test_project_humanizer_override_requires_post_edit_validation() -> None:
    root = _parse_repo_xml("assets/prompts/common/humanizer-policy.xml")
    output = root.find("./output")
    assert output is not None
    assert output.get("status") == "candidate"
    assert {
        node.get("name") for node in output.findall("./revalidate/check")
    } == {
        "language",
        "pronouns",
        "dates-and-times",
        "organizations",
        "quantities",
        "facts-and-fact-ids",
        "schema",
    }
