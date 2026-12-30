"""Deterministic, rule-based checks for Uttar Pradesh khatauni records.

No LLM or external service is used here. All share math uses Python's exact
integer Fraction arithmetic, and all name comparisons run on Unicode-normalized
text using difflib.SequenceMatcher.
"""

from difflib import SequenceMatcher
from fractions import Fraction
import re
import unicodedata

from app.models import CheckResult, KhatauniRecord, OwnerEntry

# Fuzzy-matching thresholds for comparing user ID name against owner names.
#
# Rationale for NEAR_MATCH_THRESHOLD = 0.72:
# On typical 12-25 character Devanagari full names, a spelling or matra
# difference (e.g., 'अरून कुमार तेवारी' vs 'अरुण कुमार तिवारी', or
# 'सुरेन्द्र' vs 'सुरेन्दर') changes roughly 10-25% of characters, producing
# SequenceMatcher ratios between ~0.75 and ~0.95. Unrelated names that only
# share a common surname (e.g., 'राम कुमार वर्मा' vs 'मोहन सिंह वर्मा')
# typically score ~0.40-0.65. Setting the cutoff at 0.72 catches genuine
# spelling/matra differences as near-matches while flagging clearly different
# names separately as no close match.
EXACT_MATCH_THRESHOLD = 1.0
NEAR_MATCH_THRESHOLD = 0.72

_DEVANAGARI_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")

# Zero-width characters that frequently sneak in from PDFs or copy-paste.
_ZERO_WIDTH_RE = re.compile(r"[\u200b\u200c\u200d\u2060\ufeff]")
_WHITESPACE_RE = re.compile(r"\s+")
_PUNCT_TO_SPACE_RE = re.compile(r"[.,;:\-_/()\[\]{}\"'`]+")

# Deceased prefixes. Note that 'स्व' requires a dot, colon, or whitespace after
# it so normal names like 'स्वाति' or 'स्वदेश' are not flagged.
_DECEASED_PREFIX_RE = re.compile(
    r"^(?:"
    r"स्व(?:र्गीय)?(?:\s*\.|\s*:|\s+)"
    r"|स्वः\s*"
    r"|मृतक(?:\s*\.|\s*:|\s+)"
    r"|मृत(?:\s*\.|\s*:|\s+)"
    r"|दिवंगत(?:\s*\.|\s*:|\s+)"
    r"|late(?:\s*\.|\s*:|\s+)"
    r"|deceased(?:\s*\.|\s*:|\s+)"
    r")+",
    re.IGNORECASE,
)

# Leading honorific and deceased prefixes stripped before comparing ID names
# with khatauni owner names.
_HONORIFIC_PREFIX_RE = re.compile(
    r"^(?:"
    r"स्व(?:र्गीय)?(?:\s*\.|\s*:|\s+)"
    r"|स्वः\s*"
    r"|मृतक(?:\s*\.|\s*:|\s+)"
    r"|मृत(?:\s*\.|\s*:|\s+)"
    r"|दिवंगत(?:\s*\.|\s*:|\s+)"
    r"|श्री\s+मती\s+"
    r"|श्रीमती(?:\s*\.|\s+)"
    r"|श्री(?:\s*\.|\s+)"
    r"|सुश्री(?:\s*\.|\s+)"
    r"|कुमारी(?:\s*\.|\s+)"
    r"|कु\s*\.\s*"
    r"|डॉ\s*\.\s*|डा\s*\.\s*|डॉक्टर\s+"
    r"|पं\s*\.\s*|मा\s*\.\s*|चौ\s*\.\s*"
    r"|late(?:\s*\.|\s+)"
    r"|deceased(?:\s*\.|\s+)"
    r"|mr(?:\s*\.|\s+)"
    r"|mrs(?:\s*\.|\s+)"
    r"|ms(?:\s*\.|\s+)"
    r"|shri(?:\s*\.|\s+)"
    r"|smt(?:\s*\.|\s+)"
    r"|dr(?:\s*\.|\s+)"
    r")+",
    re.IGNORECASE,
)

# Patterns for loan, mortgage, or bank charge terms in remarks.
# ASCII terms use word boundaries so words like 'riverbank' or 'discharge'
# do not trigger false positives.
_CHARGE_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("बंधक", re.compile(r"बंधक|बँधक")),
    ("ऋण", re.compile(r"ऋण")),
    ("लोन", re.compile(r"लोन")),
    ("कर्ज", re.compile(r"कर्ज|कर्ज़|कर्जा|कर्ज़ा")),
    ("रेहन", re.compile(r"रेहन|रेहनामा")),
    ("गिरवी", re.compile(r"गिरवी")),
    ("भार", re.compile(r"(?<!\S)भार|भूमि\s*भार|बैंक\s*भार")),
    ("प्रभार", re.compile(r"प्रभार")),
    ("किसान क्रेडिट कार्ड", re.compile(r"किसान\s+क्रेडिट\s+कार्ड")),
    ("केसीसी", re.compile(r"के\s*\.?\s*सी\s*\.?\s*सी\.?")),
    ("बैंक", re.compile(r"बैंक")),
    ("सहकारी समिति", re.compile(r"सहकारी\s+समिति")),
    ("वसूली / नीलामी / कुर्की", re.compile(r"वसूली|नीलामी|कुर्की")),
    ("बंधपत्र", re.compile(r"बंधपत्र")),
    ("loan", re.compile(r"\bloan(?:s)?\b", re.IGNORECASE)),
    ("mortgage", re.compile(r"\bmortgag(?:e|ed|ing)\b", re.IGNORECASE)),
    ("lien", re.compile(r"\blien(?:s)?\b", re.IGNORECASE)),
    ("charge", re.compile(r"\bcharge(?:s|d)?\b", re.IGNORECASE)),
    ("bank", re.compile(r"\bbank(?:s)?\b", re.IGNORECASE)),
    ("KCC", re.compile(r"\bk\.?\s*c\.?\s*c\.?\b", re.IGNORECASE)),
    ("hypothecation", re.compile(r"\bhypothecat(?:e|ed|ion)\b", re.IGNORECASE)),
    ("encumbrance", re.compile(r"\bencumbrance(?:s)?\b", re.IGNORECASE)),
    ("pledge", re.compile(r"\bpledg(?:e|ed)\b", re.IGNORECASE)),
)

_RELEASE_TERMS_RE = re.compile(
    r"ऋण\s*मुक्त|बंधक\s*मुक्त|भार\s*मुक्त|अदेय|नो[\s-]*ड्यूज़|loan\s+cleared|mortgage\s+released|no\s+dues",
    re.IGNORECASE,
)

_CLAUSE_SPLIT_RE = re.compile(r"[।.;\n]+")

# Explicit "no charge recorded" clauses ignored only when the whole clause
# clearly states absence of any loan/mortgage/charge. If another clause in the
# same remark mentions a charge, that other clause still triggers the check.
_NO_CHARGE_CLAUSE_RE = re.compile(
    r"^\s*(?:"
    r"कोई\s+(?:भी\s+)?(?:(?:ऋण|लोन|कर्ज|कर्ज़|बंधक|भार|बैंक\s*भार|प्रभार|अभियुक्ति)(?:\s*(?:या|अथवा|एवं|और|,)\s*(?:ऋण|लोन|कर्ज|कर्ज़|बंधक|भार|बैंक\s*भार|प्रभार|अभियुक्ति))*)\s+(?:दर्ज\s+)?नहीं(?:\s+है|\s+हैं)?"
    r"|no\s+(?:loan|mortgage|lien|bank\s+charge|charge|encumbrance)(?:\s+(?:or|and)\s+(?:loan|mortgage|lien|bank\s+charge|charge|encumbrance))*\s*(?:recorded|found|present|pending)?"
    r")\s*$",
    re.IGNORECASE,
)

_SIMPLE_FRACTION_RE = re.compile(r"^(\d+)\s*/\s*(\d+)$")
_DECIMAL_OR_INT_RE = re.compile(r"^\d+(?:\.\d+)?$")


def normalize_whitespace_and_unicode(text: str) -> str:
    """Apply NFC normalization, strip zero-width chars, and collapse spaces."""
    if not text:
        return ""
    cleaned = unicodedata.normalize("NFC", text)
    cleaned = _ZERO_WIDTH_RE.sub("", cleaned)
    cleaned = _WHITESPACE_RE.sub(" ", cleaned).strip()
    return cleaned


def normalize_name(text: str) -> str:
    """Normalize a person name for fair fuzzy comparison.

    Steps:
    1. NFC Unicode normalization and zero-width character removal.
    2. Collapse whitespace and trim.
    3. Strip leading honorific and deceased prefixes (e.g., 'स्व.', 'श्री', 'Smt.').
    4. Replace minor punctuation with spaces, lowercase ASCII, and collapse spaces.
    """
    cleaned = normalize_whitespace_and_unicode(text)
    if not cleaned:
        return ""

    # Repeat prefix stripping to handle stacked titles such as 'स्व. श्री'.
    previous = None
    while cleaned != previous:
        previous = cleaned
        cleaned = _HONORIFIC_PREFIX_RE.sub("", cleaned).strip()

    cleaned = _PUNCT_TO_SPACE_RE.sub(" ", cleaned)
    cleaned = _WHITESPACE_RE.sub(" ", cleaned).strip().lower()
    return cleaned


def has_deceased_prefix(name: str) -> bool:
    """Return True if the normalized owner name starts with a deceased prefix."""
    cleaned = normalize_whitespace_and_unicode(name)
    return bool(_DECEASED_PREFIX_RE.match(cleaned))


def parse_share(raw_share: str) -> Fraction | None:
    """Parse a share string into an exact Fraction, or None if invalid/missing.

    Accepts ASCII or Devanagari digits in forms such as '1/2', '2 / 5', '1',
    or '0.25'. Rejects negative values, zero denominators, and empty strings.
    """
    cleaned = normalize_whitespace_and_unicode(raw_share).translate(_DEVANAGARI_DIGITS)
    if not cleaned:
        return None

    frac_match = _SIMPLE_FRACTION_RE.match(cleaned)
    if frac_match:
        numerator = int(frac_match.group(1))
        denominator = int(frac_match.group(2))
        if denominator == 0:
            return None
        return Fraction(numerator, denominator)

    if _DECIMAL_OR_INT_RE.match(cleaned):
        return Fraction(cleaned)

    return None


def format_fraction(value: Fraction) -> str:
    """Format an exact Fraction cleanly without unnecessary '/1'."""
    if value.denominator == 1:
        return str(value.numerator)
    return f"{value.numerator}/{value.denominator}"


def check_shares(owners: list[OwnerEntry]) -> CheckResult:
    """Check 1: verify owner fractional shares add up exactly to 1."""
    if not owners:
        return CheckResult(
            code="shares",
            title_hi="हिस्सों का योग",
            status="needs_check",
            summary_hi="खतौनी में कोई हिस्सेदार दर्ज नहीं है, इसलिए हिस्सों का योग जाँचा नहीं जा सका।",
            details_hi=["कृपया सभी हिस्सेदारों के नाम और उनके हिस्से (जैसे 1/2, 1/3) दर्ज करें।"],
            meta={"total": None, "invalid_owners": []},
        )

    total = Fraction(0)
    missing_or_invalid: list[str] = []

    for owner in owners:
        parsed = parse_share(owner.share)
        if parsed is None:
            label = owner.name or "अनाम हिस्सेदार"
            shown = owner.share if owner.share else "खाली"
            missing_or_invalid.append(f"{label} ({shown})")
            continue
        total += parsed

    if missing_or_invalid:
        return CheckResult(
            code="shares",
            title_hi="हिस्सों का योग",
            status="needs_check",
            summary_hi="कुछ हिस्सेदारों का हिस्सा खाली है या पढ़ा नहीं जा सका — यह जाँचने लायक है।",
            details_hi=[
                f"अस्पष्ट या खाली हिस्सा: {', '.join(missing_or_invalid)}।",
                f"पढ़े जा सके हिस्सों का वर्तमान योग: {format_fraction(total)}।",
            ],
            meta={
                "total": format_fraction(total),
                "invalid_owners": missing_or_invalid,
            },
        )

    if total == Fraction(1):
        return CheckResult(
            code="shares",
            title_hi="हिस्सों का योग",
            status="ok",
            summary_hi="सभी दर्ज हिस्सेदारों के हिस्सों का कुल योग पूरा 1 है।",
            details_hi=[],
            meta={"total": "1", "difference": "0"},
        )

    diff = Fraction(1) - total
    if diff > 0:
        diff_text = f"{format_fraction(diff)} कम"
    else:
        diff_text = f"{format_fraction(-diff)} अधिक"

    return CheckResult(
        code="shares",
        title_hi="हिस्सों का योग",
        status="needs_check",
        summary_hi=f"हिस्सों का कुल योग {format_fraction(total)} है, जो 1 से {diff_text} है — यह जाँचने लायक है।",
        details_hi=[
            f"सटीक भिन्न जोड़ के अनुसार योग {format_fraction(total)} बनता है।",
            "यदि किसी हिस्सेदार का हिस्सा छूटा हो या बंटवारा अपडेट न हुआ हो, तो लेखपाल से पुष्टि कर लें।",
        ],
        meta={
            "total": format_fraction(total),
            "difference": format_fraction(abs(diff)),
            "direction": "short" if diff > 0 else "over",
        },
    )


def check_deceased_owners(owners: list[OwnerEntry]) -> CheckResult:
    """Check 2: detect owners flagged deceased or carrying a deceased prefix."""
    flagged: list[str] = []
    for owner in owners:
        if owner.is_deceased or has_deceased_prefix(owner.name):
            flagged.append(owner.name)

    if not flagged:
        return CheckResult(
            code="deceased_owner",
            title_hi="स्वर्गीय / मृतक हिस्सेदार",
            status="ok",
            summary_hi="किसी हिस्सेदार के नाम के आगे स्वर्गीय या मृतक दर्ज नहीं मिला।",
            details_hi=[],
            meta={"flagged_owners": []},
        )

    return CheckResult(
        code="deceased_owner",
        title_hi="स्वर्गीय / मृतक हिस्सेदार",
        status="needs_check",
        summary_hi="रिकॉर्ड में एक या अधिक हिस्सेदार स्वर्गीय/मृतक के रूप में दर्ज हैं — यह जाँचने लायक है।",
        details_hi=[
            f"मिले नाम: {', '.join(flagged)}।",
            "यदि विरासत (वरासत / नामान्तरण) अभी तक अपडेट नहीं हुई है, तो तहसील या लेखपाल से प्रक्रिया के बारे में पूछ लें।",
        ],
        meta={"flagged_owners": flagged},
    )


def check_name_match(owners: list[OwnerEntry], id_name: str) -> CheckResult:
    """Check 3: fuzzy-match the user's ID name against every listed owner."""
    norm_id = normalize_name(id_name)
    if not norm_id:
        return CheckResult(
            code="name_match",
            title_hi="आईडी नाम से मिलान",
            status="not_checked",
            summary_hi="आईडी के अनुसार आपका नाम नहीं भरा गया, इसलिए नाम मिलान नहीं किया गया।",
            details_hi=["चाहें तो अपना नाम लिखकर फिर से जाँच सकते हैं।"],
            meta={"match_kind": "not_checked", "best_score": None, "best_owner": None},
        )

    if not owners:
        return CheckResult(
            code="name_match",
            title_hi="आईडी नाम से मिलान",
            status="needs_check",
            summary_hi="तुलना के लिए खतौनी में कोई हिस्सेदार दर्ज नहीं है — यह जाँचने लायक है।",
            details_hi=[],
            meta={"match_kind": "no_match", "best_score": 0.0, "best_owner": None},
        )

    best_owner = ""
    best_score = -1.0
    near_matches: list[tuple[str, float]] = []

    for owner in owners:
        norm_owner = normalize_name(owner.name)
        if not norm_owner:
            continue
        if norm_owner == norm_id:
            return CheckResult(
                code="name_match",
                title_hi="आईडी नाम से मिलान",
                status="ok",
                summary_hi=f"आपका नाम हिस्सेदार '{owner.name}' से मेल खाता है।",
                details_hi=[],
                meta={
                    "match_kind": "exact",
                    "best_score": 1.0,
                    "best_owner": owner.name,
                },
            )

        score = SequenceMatcher(None, norm_id, norm_owner).ratio()
        if score > best_score:
            best_score = score
            best_owner = owner.name
        if score >= NEAR_MATCH_THRESHOLD:
            near_matches.append((owner.name, score))

    rounded_best = round(max(best_score, 0.0), 3)

    if near_matches:
        near_matches.sort(key=lambda item: item[1], reverse=True)
        names_text = ", ".join(name for name, _ in near_matches)
        return CheckResult(
            code="name_match",
            title_hi="आईडी नाम से मिलान",
            status="needs_check",
            summary_hi=(
                f"आपका नाम हिस्सेदार '{names_text}' से काफी मिलता है, लेकिन वर्तनी या मात्रा में "
                "अंतर है — यह जाँचने लायक है।"
            ),
            details_hi=[
                f"तुलना स्कोर: {rounded_best:.2f} (समान वर्तनी सीमा: {NEAR_MATCH_THRESHOLD:.2f})।",
                "खाता, आधार या सरकारी दस्तावेज़ में एक जैसी वर्तनी न होने पर भविष्य में परेशानी हो सकती है; लेखपाल से इसकी पुष्टि कर लें।",
            ],
            meta={
                "match_kind": "near_match",
                "best_score": rounded_best,
                "best_owner": near_matches[0][0],
            },
        )

    return CheckResult(
        code="name_match",
        title_hi="आईडी नाम से मिलान",
        status="needs_check",
        summary_hi=(
            "आपका आईडी नाम खतौनी में दर्ज किसी भी हिस्सेदार से पर्याप्त रूप से मेल नहीं खाया — "
            "यह जाँचने लायक है।"
        ),
        details_hi=[
            (
                f"सबसे करीबी दर्ज नाम '{best_owner}' रहा (तुलना स्कोर: {rounded_best:.2f})।"
                if best_owner
                else "कोई तुलना योग्य नाम नहीं मिला।"
            ),
            "संभव है नाम लिखने में अंतर हो या नामान्तरण/वरासत अभी दर्ज न हुई हो।",
        ],
        meta={
            "match_kind": "no_match",
            "best_score": rounded_best,
            "best_owner": best_owner or None,
        },
    )


def check_remarks_charge(remarks: str) -> CheckResult:
    """Check 4: look for loan, mortgage, or bank charge terms in remarks."""
    cleaned = normalize_whitespace_and_unicode(remarks)
    if not cleaned:
        return CheckResult(
            code="remarks_charge",
            title_hi="टिप्पणी में ऋण या बैंक भार",
            status="ok",
            summary_hi="टिप्पणी खाली है — किसी ऋण, बंधक या बैंक भार का उल्लेख नहीं मिला।",
            details_hi=[],
            meta={"matched_terms": [], "mentions_release": False},
        )

    active_clauses = [
        clause.strip()
        for clause in _CLAUSE_SPLIT_RE.split(cleaned)
        if clause.strip() and not _NO_CHARGE_CLAUSE_RE.match(clause)
    ]
    searchable_text = " । ".join(active_clauses)

    matched_terms: list[str] = []
    for label, pattern in _CHARGE_PATTERNS:
        if pattern.search(searchable_text):
            matched_terms.append(label)

    if not matched_terms:
        return CheckResult(
            code="remarks_charge",
            title_hi="टिप्पणी में ऋण या बैंक भार",
            status="ok",
            summary_hi="टिप्पणी में किसी ऋण, बंधक या बैंक भार से जुड़ा शब्द नहीं मिला।",
            details_hi=[],
            meta={"matched_terms": [], "mentions_release": False},
        )

    mentions_release = bool(_RELEASE_TERMS_RE.search(searchable_text))
    if mentions_release:
        summary = (
            "टिप्पणी में ऋण या बंधक-मुक्ति से जुड़े शब्द मिले हैं — जाँच लें कि मुक्ति आदेश "
            "सही तरह से दर्ज हो।"
        )
    else:
        summary = (
            "टिप्पणी में ऋण, बंधक या बैंक भार से जुड़े शब्द मिले हैं — यह जाँचने लायक है।"
        )

    return CheckResult(
        code="remarks_charge",
        title_hi="टिप्पणी में ऋण या बैंक भार",
        status="needs_check",
        summary_hi=summary,
        details_hi=[
            f"मिले शब्द: {', '.join(matched_terms)}।",
            "यदि ऋण चुका दिया गया है या आपको इसकी जानकारी नहीं है, तो संबंधित बैंक और तहसील में स्थिति की पुष्टि कर लें।",
        ],
        meta={"matched_terms": matched_terms, "mentions_release": mentions_release},
    )


def run_all_checks(record: KhatauniRecord) -> list[CheckResult]:
    """Run all four rule-based checks on a reviewed khatauni record."""
    return [
        check_shares(record.owners),
        check_deceased_owners(record.owners),
        check_name_match(record.owners, record.id_name),
        check_remarks_charge(record.remarks),
    ]
