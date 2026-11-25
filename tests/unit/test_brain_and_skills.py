"""SK-1..SK-5 support code: validators and brain scripts (CI checks of SRS 6.2) + DEF-004."""

import shutil
import sys

from tests.conftest import ROOT

sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "skills" / "brain-query" / "scripts"))

import brain_query  # noqa: E402

import brainlib  # noqa: E402
import validate_brain  # noqa: E402
import validate_skills  # noqa: E402


def test_all_skills_valid():
    for folder in sorted((ROOT / "skills").iterdir()):
        if folder.is_dir():
            assert validate_skills.validate_skill(folder) == [], folder.name


def test_skill_validator_catches_bad_name(tmp_path):
    bad = tmp_path / "Bad_Skill"
    bad.mkdir()
    (bad / "SKILL.md").write_text("---\nname: Bad_Skill\ndescription: x\n---\nbody\n")
    errors = validate_skills.validate_skill(bad)
    assert any("lowercase" in e for e in errors)
    assert any("distilled brain note" in e for e in errors)


def test_vault_valid_and_has_10_research_notes():
    assert validate_brain.validate() == []
    research = [
        p
        for p in brainlib.note_files()
        if brainlib.parse_note(p.read_text())[0].get("type") == "research"
    ]
    assert len(research) >= 10


def test_brain_validator_detects_broken_link_and_bad_status(tmp_path):
    vault = tmp_path / "brain"
    shutil.copytree(ROOT / "brain", vault)
    (vault / "resources" / "bad.md").write_text(
        brainlib.dump_note(
            {
                "title": "Bad",
                "type": "research",
                "status": "inbox",
                "created": "2026-11-25",
                "tags": [],
                "sources": ["x"],
            },
            "[[does-not-exist]]",
        )
    )
    errors = validate_brain.validate(vault, ROOT / "docs" / "adr")
    assert any("broken wikilink [[does-not-exist]]" in e for e in errors)
    assert any("must have status distilled" in e for e in errors)


def test_frontmatter_roundtrip():
    meta = {
        "title": "T",
        "type": "research",
        "status": "inbox",
        "created": "2026-11-25",
        "tags": ["a", "b"],
        "ai_assisted": True,
    }
    parsed, body = brainlib.parse_note(brainlib.dump_note(meta, "# T\n\nbody"))
    assert parsed == meta and body.startswith("# T")


def test_def004_brain_query_splits_hyphenated_titles():
    """DEF-004: 'related-videos' was one token, so the related-videos note was not found."""
    assert "related" in brain_query.tokens("No related-videos endpoint")
    assert "search.list" in brain_query.tokens("search.list quota")
    top = brain_query.query("why can't we get related videos from the API", 1)
    assert top[0]["note"] == "[[no-related-videos-endpoint]]"
