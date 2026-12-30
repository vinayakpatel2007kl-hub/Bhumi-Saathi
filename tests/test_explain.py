"""Unit tests for the plain-Hindi explanation and checklist builder."""

from app.checks import run_all_checks
from app.explain import DISCLAIMER_HI, OFFICIAL_PORTAL_URL, build_explanation, speak_fraction_hi
from app.models import KhatauniRecord, OwnerEntry

FORBIDDEN_PHRASES = [
    "गलत है",
    "अवैध है",
    "फर्जी है",
    "wrong",
    "illegal",
    "fraud",
    "कानूनी सलाह है",
]


def _assert_safe_wording(text: str) -> None:
    lowered = text.lower()
    for phrase in FORBIDDEN_PHRASES:
        assert phrase.lower() not in lowered, f"Forbidden phrase found: {phrase}"


def test_speak_fraction_hi() -> None:
    assert speak_fraction_hi("1/2") == "आधा हिस्सा"
    assert speak_fraction_hi("1/3") == "1 बटा 3"
    assert speak_fraction_hi("1/4") == "एक चौथाई हिस्सा"
    assert speak_fraction_hi("3/4") == "तीन चौथाई हिस्सा"
    assert speak_fraction_hi("1") == "पूरा 1"
    assert speak_fraction_hi("invalid") == "हिस्सा स्पष्ट नहीं है"


def test_clean_record_explanation() -> None:
    record = KhatauniRecord(
        khata_number="00124",
        gata_number="418",
        area="1.2500",
        area_unit="हेक्टेयर",
        village="फतेहपुर कला",
        owners=[
            OwnerEntry(name="रामकिशन वर्मा", share="1/2"),
            OwnerEntry(name="हरिप्रसाद वर्मा", share="1/2"),
        ],
        remarks="कोई ऋण या भार दर्ज नहीं।",
        id_name="रामकिशन वर्मा",
    )
    checks = run_all_checks(record)
    explanation, voice_text, checklist = build_explanation(record, checks)

    assert checklist == []
    assert "00124" in explanation
    assert "418" in explanation
    assert "जाँचने लायक बिंदु नहीं मिला" in explanation
    assert "https://" not in voice_text
    assert "आधा हिस्सा" in voice_text
    assert OFFICIAL_PORTAL_URL == "https://upbhulekh.gov.in"
    assert "कानूनी सलाह देता है" in DISCLAIMER_HI
    _assert_safe_wording(explanation)
    _assert_safe_wording(voice_text)


def test_flagged_record_explanation_uses_jaachne_layak_wording() -> None:
    record = KhatauniRecord(
        khata_number="00642",
        gata_number="885/2",
        area="2.1000",
        area_unit="हेक्टेयर",
        owners=[
            OwnerEntry(name="स्व. रामनरेश तिवारी", share="1/2", is_deceased=True),
            OwnerEntry(name="अरून कुमार तेवारी", share="1/3", is_deceased=False),
        ],
        remarks="काल्पनिक सहकारी बैंक से कृषि ऋण और बंधक दर्ज।",
        id_name="श्री अरुण कुमार तिवारी",
    )
    checks = run_all_checks(record)
    explanation, voice_text, checklist = build_explanation(record, checks)

    assert len(checklist) == 4
    assert "जाँचने लायक" in explanation
    assert "जाँचने लायक" in voice_text
    for item in checklist:
        assert item.ask_hi
        _assert_safe_wording(item.guidance_hi)
        _assert_safe_wording(item.ask_hi)
    _assert_safe_wording(explanation)
    _assert_safe_wording(voice_text)
