"""Unit tests for the deterministic rule-based checks engine."""

from difflib import SequenceMatcher
from fractions import Fraction
import json
from pathlib import Path

import pytest

from app.checks import (
    NEAR_MATCH_THRESHOLD,
    check_deceased_owners,
    check_name_match,
    check_remarks_charge,
    check_shares,
    format_fraction,
    normalize_name,
    parse_share,
    run_all_checks,
)
from app.models import KhatauniRecord, OwnerEntry, SampleRecord

SAMPLES_PATH = Path(__file__).resolve().parent.parent / "app" / "samples" / "fictional_records.json"


def _load_samples() -> dict[str, SampleRecord]:
    raw = json.loads(SAMPLES_PATH.read_text(encoding="utf-8"))
    return {item["id"]: SampleRecord.model_validate(item) for item in raw}


# --- Share arithmetic tests ---


def test_parse_share_formats() -> None:
    assert parse_share("1/2") == Fraction(1, 2)
    assert parse_share(" 2 / 5 ") == Fraction(2, 5)
    assert parse_share("१/३") == Fraction(1, 3)
    assert parse_share("0.25") == Fraction(1, 4)
    assert parse_share("1") == Fraction(1, 1)
    assert parse_share("") is None
    assert parse_share("1/0") is None
    assert parse_share("-1/2") is None
    assert parse_share("आधा") is None


def test_check_shares_exact_fraction_sum_to_one() -> None:
    owners = [
        OwnerEntry(name="क", share="1/3"),
        OwnerEntry(name="ख", share="1/3"),
        OwnerEntry(name="ग", share="1/3"),
    ]
    result = check_shares(owners)
    assert result.status == "ok"
    assert result.meta["total"] == "1"


def test_check_shares_exact_decimal_sum_to_one() -> None:
    # 0.1 + 0.2 + 0.7 is notorious in floating point; Fraction handles it exactly.
    owners = [
        OwnerEntry(name="क", share="0.1"),
        OwnerEntry(name="ख", share="0.2"),
        OwnerEntry(name="ग", share="0.7"),
    ]
    result = check_shares(owners)
    assert result.status == "ok"
    assert result.meta["total"] == "1"


def test_check_shares_short_and_over() -> None:
    short_result = check_shares(
        [OwnerEntry(name="क", share="1/2"), OwnerEntry(name="ख", share="1/3")]
    )
    assert short_result.status == "needs_check"
    assert short_result.meta["total"] == "5/6"
    assert short_result.meta["difference"] == "1/6"
    assert short_result.meta["direction"] == "short"

    over_result = check_shares(
        [OwnerEntry(name="क", share="2/3"), OwnerEntry(name="ख", share="1/2")]
    )
    assert over_result.status == "needs_check"
    assert over_result.meta["total"] == "7/6"
    assert over_result.meta["difference"] == "1/6"
    assert over_result.meta["direction"] == "over"


def test_check_shares_missing_or_empty_owners() -> None:
    empty_res = check_shares([])
    assert empty_res.status == "needs_check"

    blank_res = check_shares(
        [OwnerEntry(name="राम", share="1/2"), OwnerEntry(name="श्याम", share="")]
    )
    assert blank_res.status == "needs_check"
    assert "श्याम (खाली)" in blank_res.meta["invalid_owners"]


def test_format_fraction() -> None:
    assert format_fraction(Fraction(2, 2)) == "1"
    assert format_fraction(Fraction(5, 6)) == "5/6"


# --- Deceased owner tests ---


@pytest.mark.parametrize(
    "name,is_deceased,expected",
    [
        ("स्व. रामलाल शर्मा", False, "needs_check"),
        ("स्वर्गीय मोहन प्रसाद", False, "needs_check"),
        ("मृतक देवी सिंह", False, "needs_check"),
        ("Late Hari Prasad", False, "needs_check"),
        ("स्व. श्री केशव वर्मा", False, "needs_check"),
        ("राजू वर्मा", True, "needs_check"),
        ("स्वाति देवी", False, "ok"),
        ("स्वदेश कुमार", False, "ok"),
        ("राधा देवी", False, "ok"),
    ],
)
def test_check_deceased_owners(name: str, is_deceased: bool, expected: str) -> None:
    result = check_deceased_owners([OwnerEntry(name=name, share="1", is_deceased=is_deceased)])
    assert result.status == expected


# --- Name normalization and fuzzy threshold tests ---


def test_normalize_name_strips_zero_width_honorifics_and_spaces() -> None:
    import unicodedata

    raw_a = "स्व.\u200b  श्री\u200d   अरुण   कुमार  तिवारी "
    raw_b = "अरुण कुमार तिवारी"
    assert normalize_name(raw_a) == normalize_name(raw_b)

    # NFD decomposed vs NFC composed should normalize identically.
    nfc_sample = unicodedata.normalize("NFC", "रफ़ीक़ अहमद")
    nfd_sample = unicodedata.normalize("NFD", "रफ़ीक़ अहमद")
    assert normalize_name(nfd_sample) == normalize_name(nfc_sample)


def test_check_name_match_blank_id_is_not_checked() -> None:
    result = check_name_match([OwnerEntry(name="राम कुमार", share="1")], "")
    assert result.status == "not_checked"
    assert result.meta["match_kind"] == "not_checked"


def test_check_name_match_exact_suppresses_similar_co_owner() -> None:
    owners = [
        OwnerEntry(name="राम कुमार वर्मा", share="1/2"),
        OwnerEntry(name="श्याम कुमार वर्मा", share="1/2"),
    ]
    result = check_name_match(owners, "श्री राम कुमार वर्मा")
    assert result.status == "ok"
    assert result.meta["match_kind"] == "exact"


def test_check_name_match_just_above_threshold_is_near_match() -> None:
    # Construct two strings whose SequenceMatcher ratio sits right above 0.72.
    id_name = "abcdefghij"  # 10 chars
    # 7 shared + 3 different -> ratio = 2*7 / (10+9) = 14/19 = 0.7368 >= 0.72
    owner_name = "abcdefgxy"
    score = SequenceMatcher(None, normalize_name(id_name), normalize_name(owner_name)).ratio()
    assert score >= NEAR_MATCH_THRESHOLD
    assert score < 1.0

    result = check_name_match([OwnerEntry(name=owner_name, share="1")], id_name)
    assert result.status == "needs_check"
    assert result.meta["match_kind"] == "near_match"


def test_check_name_match_just_below_threshold_is_no_match() -> None:
    # 7 shared + others -> ratio = 2*7 / (10+10) = 14/20 = 0.70 < 0.72
    id_name = "abcdefghij"
    owner_name = "abcdefgxyz"
    score = SequenceMatcher(None, normalize_name(id_name), normalize_name(owner_name)).ratio()
    assert score < NEAR_MATCH_THRESHOLD

    result = check_name_match([OwnerEntry(name=owner_name, share="1")], id_name)
    assert result.status == "needs_check"
    assert result.meta["match_kind"] == "no_match"


def test_check_name_match_devanagari_near_match_and_unrelated() -> None:
    near = check_name_match([OwnerEntry(name="सुरेन्द्र कुमार यादव", share="1")], "सुरेन्दर कुमार यादव")
    assert near.status == "needs_check"
    assert near.meta["match_kind"] == "near_match"

    unrelated = check_name_match([OwnerEntry(name="मोहन सिंह वर्मा", share="1")], "अरुण कुमार तिवारी")
    assert unrelated.status == "needs_check"
    assert unrelated.meta["match_kind"] == "no_match"


# --- Remarks loan / mortgage / bank charge tests ---


@pytest.mark.parametrize(
    "remarks,expected",
    [
        ("", "ok"),
        ("कोई ऋण या भार दर्ज नहीं।", "ok"),
        ("सामान्य कृषि भूमि।", "ok"),
        ("Near riverbank road, no discharge issue.", "ok"),
        ("बैंक से किसान क्रेडिट कार्ड (KCC) ऋण के अंतर्गत बंधक।", "needs_check"),
        ("Land mortgaged under agricultural loan.", "needs_check"),
        ("बैंक से ऋण मुक्त।", "needs_check"),
        ("सहकारी समिति में बंधपत्र दर्ज।", "needs_check"),
    ],
)
def test_check_remarks_charge(remarks: str, expected: str) -> None:
    result = check_remarks_charge(remarks)
    assert result.status == expected


def test_check_remarks_flags_release_context() -> None:
    result = check_remarks_charge("बैंक ऋण मुक्त किया गया।")
    assert result.status == "needs_check"
    assert result.meta["mentions_release"] is True


def test_check_remarks_mixed_negation_and_charge_still_flags() -> None:
    result = check_remarks_charge("कोई ऋण दर्ज नहीं। बैंक बंधक दर्ज।")
    assert result.status == "needs_check"
    assert "बंधक" in result.meta["matched_terms"]


def test_all_six_fictional_samples() -> None:
    samples = _load_samples()
    assert len(samples) == 6

    expected_needs_check = {
        "clean": set(),
        "share_mismatch": {"shares"},
        "deceased_owner": {"deceased_owner"},
        "name_mismatch": {"name_match"},
        "bank_charge": {"remarks_charge"},
        "combined_demo": {"shares", "deceased_owner", "name_match", "remarks_charge"},
    }

    for sample_id, expected_codes in expected_needs_check.items():
        record: KhatauniRecord = samples[sample_id].record
        results = run_all_checks(record)
        flagged = {r.code for r in results if r.status == "needs_check"}
        assert flagged == expected_codes, f"Unexpected check outcome for sample '{sample_id}': {flagged}"
