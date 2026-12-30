"""Pydantic data models for khatauni records, check results, and API responses."""

from typing import Literal

from pydantic import BaseModel, Field, field_validator


CheckStatus = Literal["ok", "needs_check", "not_checked"]
NameMatchKind = Literal["exact", "near_match", "no_match", "not_checked"]


class OwnerEntry(BaseModel):
    """One owner (खातेदार / हिस्सेदार) listed on a khatauni record."""

    name: str = Field(..., min_length=1, max_length=200, description="Owner name as written on the record")
    share: str = Field(default="", max_length=40, description="Fractional share such as '1/2', '1/3', or '0.25'")
    is_deceased: bool = Field(default=False, description="Whether the owner is marked deceased on the record")

    @field_validator("name", "share")
    @classmethod
    def strip_text(cls, value: str) -> str:
        return value.strip()


class KhatauniRecord(BaseModel):
    """Reviewed khatauni record submitted for deterministic rule-based checking."""

    khata_number: str = Field(..., min_length=1, max_length=50, description="Khata number (खाता संख्या)")
    gata_number: str = Field(..., min_length=1, max_length=50, description="Gata/khasra number (गाटा संख्या)")
    area: str = Field(..., min_length=1, max_length=40, description="Plot area as text, e.g. '1.2500'")
    area_unit: str = Field(default="हेक्टेयर", min_length=1, max_length=40, description="Unit for area")
    village: str = Field(default="", max_length=120)
    tehsil: str = Field(default="", max_length=120)
    district: str = Field(default="", max_length=120)
    owners: list[OwnerEntry] = Field(default_factory=list, max_length=100)
    remarks: str = Field(default="", max_length=2000, description="Remarks / abhyukti (टिप्पणी / अभ्युक्ति)")
    id_name: str = Field(default="", max_length=200, description="Optional user name from ID for fuzzy matching")

    @field_validator("khata_number", "gata_number", "area", "area_unit", "village", "tehsil", "district", "remarks", "id_name")
    @classmethod
    def strip_text(cls, value: str) -> str:
        return value.strip()


class SampleRecord(BaseModel):
    """Fictional sample khatauni bundled for quick testing and demos."""

    id: str
    title_hi: str
    description_hi: str
    record: KhatauniRecord


class CheckResult(BaseModel):
    """Outcome of one deterministic rule-based check."""

    code: Literal["shares", "deceased_owner", "name_match", "remarks_charge"]
    title_hi: str
    status: CheckStatus
    summary_hi: str
    details_hi: list[str] = Field(default_factory=list)
    meta: dict[str, str | float | bool | list[str] | None] = Field(default_factory=dict)


class ChecklistItem(BaseModel):
    """Plain-Hindi item worth checking with the lekhpal or tehsil."""

    code: str
    title_hi: str
    guidance_hi: str
    ask_hi: str


class AnalyzeResponse(BaseModel):
    """Response returned by POST /api/analyze."""

    explanation_hi: str
    voice_text_hi: str
    overall_status: Literal["clean", "needs_check"]
    checks: list[CheckResult]
    checklist: list[ChecklistItem]
    disclaimer_hi: str
    official_portal_url: str
