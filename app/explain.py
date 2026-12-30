"""Plain-Hindi explanation and lekhpal/tehsil checklist builder.

Generates clear, respectful Hindi text deterministically from a reviewed
khatauni record and its rule-based check results. Never declares a record
'wrong' and never provides legal advice.
"""

from fractions import Fraction

from app.checks import parse_share
from app.models import CheckResult, ChecklistItem, KhatauniRecord

OFFICIAL_PORTAL_URL = "https://upbhulekh.gov.in"

DISCLAIMER_HI = (
    "महत्वपूर्ण सूचना: यह टूल केवल जानकारी को आसान हिंदी में समझने में मदद करता है। "
    "यह किसी रिकॉर्ड को गलत घोषित नहीं करता और न ही कानूनी सलाह देता है। अंतिम पुष्टि के लिए "
    "अपने लेखपाल, तहसील या आधिकारिक पोर्टल यूपी भूलेख पर रिकॉर्ड अवश्य देखें।"
)

_QUESTION_BY_CODE: dict[str, str] = {
    "shares": "लेखपाल जी से पूछें: सभी हिस्सेदारों के हिस्से जोड़ने पर पूरा 1 क्यों नहीं हो रहा है, और क्या कोई बंटवारा या वरासत अपडेट होना बाकी है?",
    "deceased_owner": "लेखपाल जी या तहसील में पूछें: स्वर्गीय दर्ज नाम के बाद वरासत (नामान्तरण) की स्थिति क्या है और उसके लिए कौन से कागज़ लगेंगे?",
    "name_match": "लेखपाल जी से पूछें: खतौनी और मेरी आईडी के नाम की वर्तनी को एक जैसा कैसे कराया जा सकता है?",
    "remarks_charge": "संबंधित बैंक या तहसील में पूछें: क्या यह ऋण या बंधक अभी चालू है, या चुकता होने के बाद उसका मुक्ति आदेश दर्ज होना बाकी है?",
}


def speak_fraction_hi(raw_share: str) -> str:
    """Convert a share string into natural spoken Hindi for TTS."""
    parsed = parse_share(raw_share)
    if parsed is None:
        return "हिस्सा स्पष्ट नहीं है"
    if parsed == Fraction(1, 2):
        return "आधा हिस्सा"
    if parsed == Fraction(1, 4):
        return "एक चौथाई हिस्सा"
    if parsed == Fraction(3, 4):
        return "तीन चौथाई हिस्सा"
    if parsed.denominator == 1:
        return f"पूरा {parsed.numerator}"
    return f"{parsed.numerator} बटा {parsed.denominator}"


def _format_location_hi(record: KhatauniRecord) -> str:
    parts: list[str] = []
    if record.village:
        parts.append(f"ग्राम {record.village}")
    if record.tehsil:
        parts.append(f"तहसील {record.tehsil}")
    if record.district:
        parts.append(f"जिला {record.district}")
    return ", ".join(parts)


def build_checklist(checks: list[CheckResult]) -> list[ChecklistItem]:
    """Turn every 'needs_check' rule result into a calm lekhpal/tehsil checklist item."""
    items: list[ChecklistItem] = []
    for result in checks:
        if result.status != "needs_check":
            continue

        guidance_parts = [result.summary_hi, *result.details_hi]
        guidance = " ".join(part for part in guidance_parts if part)

        ask_text = _QUESTION_BY_CODE.get(
            result.code,
            "लेखपाल या तहसील में इस बिंदु की पुष्टि कर लें।",
        )
        if result.code == "name_match" and result.meta.get("match_kind") == "no_match":
            ask_text = (
                "लेखपाल जी से पूछें: मेरा नाम इस खतौनी के किस हिस्सेदार से जुड़ा है, "
                "या क्या नामान्तरण / वरासत अभी दर्ज होनी बाकी है?"
            )
        elif result.code == "remarks_charge" and result.meta.get("mentions_release"):
            ask_text = (
                "संबंधित बैंक या तहसील में पूछें: ऋण मुक्त होने का आदेश खतौनी में पूरी तरह "
                "दर्ज हो चुका है या नहीं, और क्या कोई अतिरिक्त प्रमाणपत्र सुरक्षित रखना चाहिए?"
            )

        items.append(
            ChecklistItem(
                code=result.code,
                title_hi=result.title_hi,
                guidance_hi=guidance,
                ask_hi=ask_text,
            )
        )
    return items


def build_explanation(
    record: KhatauniRecord, checks: list[CheckResult]
) -> tuple[str, str, list[ChecklistItem]]:
    """Return (explanation_hi, voice_text_hi, checklist) for a reviewed record."""
    location_text = _format_location_hi(record)
    intro_parts = []
    if location_text:
        intro_parts.append(f"यह रिकॉर्ड {location_text} से संबंधित है।")
    intro_parts.append(
        f"खाता संख्या {record.khata_number}, गाटा संख्या {record.gata_number} है "
        f"और कुल क्षेत्रफल {record.area} {record.area_unit} दर्ज है।"
    )

    owner_lines: list[str] = []
    owner_voice_lines: list[str] = []
    if record.owners:
        intro_parts.append(f"इसमें कुल {len(record.owners)} हिस्सेदार दर्ज हैं।")
        for owner in record.owners:
            share_text = owner.share if owner.share else "दर्ज नहीं"
            deceased_note = " (स्वर्गीय / मृतक चिह्नित)" if owner.is_deceased else ""
            owner_lines.append(f"- {owner.name}{deceased_note}: हिस्सा {share_text}")

            spoken_share = speak_fraction_hi(owner.share) if owner.share else "हिस्सा दर्ज नहीं"
            spoken_deceased = ", मृतक चिह्नित" if owner.is_deceased else ""
            owner_voice_lines.append(f"{owner.name}{spoken_deceased}, {spoken_share}")
    else:
        intro_parts.append("इस समय कोई हिस्सेदार दर्ज नहीं किया गया है।")

    remarks_text = record.remarks if record.remarks else "कोई टिप्पणी दर्ज नहीं है।"
    checklist = build_checklist(checks)

    share_check = next((c for c in checks if c.code == "shares"), None)
    share_summary_hi = share_check.summary_hi if share_check else ""

    explanation_blocks = [" ".join(intro_parts)]
    if owner_lines:
        explanation_blocks.append("दर्ज हिस्सेदार:\n" + "\n".join(owner_lines))
    if share_summary_hi:
        explanation_blocks.append(share_summary_hi)
    explanation_blocks.append(f"टिप्पणी: {remarks_text}")

    if checklist:
        explanation_blocks.append(
            f"कुल {len(checklist)} बिंदु ऐसे मिले जो लेखपाल या तहसील में जाँचने लायक हैं। "
            "यह केवल सहायक जानकारी है; अंतिम पुष्टि आधिकारिक रिकॉर्ड से करें।"
        )
    else:
        explanation_blocks.append(
            "चारों सामान्य जाँचों में कोई विशेष जाँचने लायक बिंदु नहीं मिला। "
            "फिर भी अंतिम पुष्टि के लिए आधिकारिक यूपी भूलेख पोर्टल पर रिकॉर्ड देख लें।"
        )

    explanation_hi = "\n\n".join(explanation_blocks)

    # Voice readout omits URLs, bullets, and slash notation for smooth hi-IN TTS.
    voice_parts = ["भूमि साथी द्वारा सरल हिंदी विवरण।"]
    if location_text:
        voice_parts.append(f"स्थान: {location_text}।")
    voice_parts.append(
        f"खाता संख्या {record.khata_number}। गाटा संख्या {record.gata_number}। "
        f"क्षेत्रफल {record.area} {record.area_unit}।"
    )
    if owner_voice_lines:
        voice_parts.append(
            f"कुल {len(owner_voice_lines)} हिस्सेदार दर्ज हैं। " + "। ".join(owner_voice_lines) + "।"
        )
    if share_check and share_check.meta.get("total"):
        total_spoken = share_check.meta["total"]
        if isinstance(total_spoken, str) and "/" in total_spoken:
            num, den = total_spoken.split("/", 1)
            voice_parts.append(f"हिस्सों का कुल जोड़ {num} बटा {den} है।")
        elif total_spoken == "1":
            voice_parts.append("सभी हिस्सेदारों के हिस्सों का जोड़ पूरा 1 है।")
    if record.remarks:
        voice_parts.append(f"टिप्पणी: {record.remarks}")

    if checklist:
        voice_parts.append(
            f"लेखपाल या तहसील में जाँचने लायक कुल {len(checklist)} बिंदु मिले हैं।"
        )
        for index, item in enumerate(checklist, start=1):
            voice_parts.append(f"बिंदु {index}: {item.title_hi}। {item.guidance_hi}")
    else:
        voice_parts.append("चारों सामान्य जाँचों में कोई विशेष जाँचने लायक बिंदु नहीं मिला।")

    voice_parts.append(
        "ध्यान दें, यह केवल जानकारी समझने के लिए है, कानूनी सलाह नहीं। "
        "अंतिम पुष्टि लेखपाल, तहसील या यूपी भूलेख पोर्टल से करें।"
    )

    voice_text_hi = " ".join(part.strip() for part in voice_parts if part.strip())
    return explanation_hi, voice_text_hi, checklist
