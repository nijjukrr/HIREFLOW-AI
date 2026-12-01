import re
from dataclasses import dataclass

from backend.app.resumes.parsers import ParsedResume
from backend.app.schemas.resumes import (
    CandidateProfileData,
    EducationItem,
    EvidenceReference,
    ExperienceItem,
    ExtractedField,
    ProjectItem,
    SkillItem,
)

EMAIL_PATTERN = re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", re.IGNORECASE)
PHONE_PATTERN = re.compile(r"(?<!\w)(?:\+?\d[\d ()-]{7,}\d)(?!\w)")
INSTRUCTION_PATTERN = re.compile(
    r"\b(ignore (?:all |any )?(?:previous|prior) instructions|system prompt|assistant:)\b",
    re.IGNORECASE,
)
SECTION_ALIASES = {
    "skills": "skills",
    "technical skills": "skills",
    "core skills": "skills",
    "experience": "experience",
    "work experience": "experience",
    "professional experience": "experience",
    "employment": "experience",
    "education": "education",
    "academic background": "education",
    "projects": "projects",
    "selected projects": "projects",
}


@dataclass(frozen=True)
class LineRef:
    text: str
    page_number: int
    source_kind: str
    start_offset: int


def _lines(parsed: ParsedResume) -> list[LineRef]:
    result: list[LineRef] = []
    for page in parsed.pages:
        cursor = 0
        for raw_line in page.text.splitlines():
            stripped = raw_line.strip()
            if stripped:
                start = page.text.find(stripped, cursor)
                if start < 0:
                    start = cursor
                result.append(LineRef(stripped, page.page_number, page.source_kind, start))
                cursor = start + len(stripped)
    return result


def _evidence(line: LineRef) -> EvidenceReference:
    snippet = line.text[:500]
    return EvidenceReference(
        page_number=line.page_number,
        source_kind=line.source_kind,
        snippet=snippet,
        start_offset=line.start_offset,
        end_offset=line.start_offset + len(snippet),
    )


def _section_name(line: str) -> tuple[str | None, str]:
    normalized = re.sub(r"[^a-z ]", "", line.lower()).strip()
    if normalized in SECTION_ALIASES:
        return SECTION_ALIASES[normalized], ""
    if ":" in line:
        heading, remainder = line.split(":", 1)
        normalized_heading = re.sub(r"[^a-z ]", "", heading.lower()).strip()
        if normalized_heading in SECTION_ALIASES:
            return SECTION_ALIASES[normalized_heading], remainder.strip()
    return None, ""


def _candidate_name(lines: list[LineRef]) -> ExtractedField | None:
    for line in lines[:8]:
        if EMAIL_PATTERN.search(line.text) or PHONE_PATTERN.search(line.text):
            continue
        words = line.text.split()
        if 2 <= len(words) <= 6 and all(re.fullmatch(r"[A-Za-z.'-]+", word) for word in words):
            if line.text.lower() not in SECTION_ALIASES:
                return ExtractedField(value=line.text, uncertainty=0.15, evidence=_evidence(line))
    return None


def _first_match(
    lines: list[LineRef], pattern: re.Pattern[str], uncertainty: float
) -> ExtractedField | None:
    for line in lines:
        match = pattern.search(line.text)
        if match:
            return ExtractedField(
                value=match.group(0).strip(), uncertainty=uncertainty, evidence=_evidence(line)
            )
    return None


def _split_skills(text: str) -> list[str]:
    cleaned = re.sub(r"^[•●▪\-–—*]+\s*", "", text).strip()
    values = re.split(r"[,;|•●▪]", cleaned)
    return [value.strip(" .-–—") for value in values if 1 <= len(value.strip(" .-–—")) <= 120]


def extract_candidate_profile(parsed: ParsedResume) -> CandidateProfileData:
    lines = _lines(parsed)
    safety_flags = []
    if any(INSTRUCTION_PATTERN.search(line.text) for line in lines):
        safety_flags.append("instruction_like_content_detected")

    sections: dict[str, list[LineRef]] = {key: [] for key in set(SECTION_ALIASES.values())}
    current_section: str | None = None
    for line in lines:
        section, remainder = _section_name(line.text)
        if section:
            current_section = section
            if remainder and not INSTRUCTION_PATTERN.search(remainder):
                remainder_start = line.start_offset + line.text.find(remainder)
                sections[section].append(
                    LineRef(remainder, line.page_number, line.source_kind, remainder_start)
                )
            continue
        if current_section and not INSTRUCTION_PATTERN.search(line.text):
            sections[current_section].append(line)

    skills: list[SkillItem] = []
    seen_skills: set[str] = set()
    for line in sections["skills"]:
        for name in _split_skills(line.text):
            key = name.casefold()
            if key not in seen_skills:
                seen_skills.add(key)
                skills.append(SkillItem(name=name, uncertainty=0.1, evidence=_evidence(line)))

    experience: list[ExperienceItem] = []
    for line in sections["experience"]:
        clean = re.sub(r"^[•●▪\-–—*]+\s*", "", line.text).strip()
        if not clean:
            continue
        parts = [part.strip() for part in clean.split("|")]
        experience.append(
            ExperienceItem(
                title=parts[0] if len(parts) >= 2 else None,
                organization=parts[1] if len(parts) >= 2 else None,
                period=parts[2] if len(parts) >= 3 else None,
                summary=clean,
                uncertainty=0.2 if len(parts) >= 2 else 0.4,
                evidence=_evidence(line),
            )
        )

    education = [
        EducationItem(qualification=line.text, uncertainty=0.2, evidence=_evidence(line))
        for line in sections["education"]
        if line.text
    ]
    projects = [
        ProjectItem(
            name=line.text.split("|", 1)[0].strip(),
            summary=line.text,
            uncertainty=0.25,
            evidence=_evidence(line),
        )
        for line in sections["projects"]
        if line.text
    ]
    profile = CandidateProfileData(
        full_name=_candidate_name(lines),
        email=_first_match(lines, EMAIL_PATTERN, 0.02),
        phone=_first_match(lines, PHONE_PATTERN, 0.1),
        skills=skills,
        experience=experience,
        education=education,
        projects=projects,
        safety_flags=safety_flags,
    )
    return CandidateProfileData.model_validate(profile.model_dump())


def iter_profile_evidence(
    profile: CandidateProfileData,
) -> list[tuple[str, EvidenceReference, float]]:
    evidence: list[tuple[str, EvidenceReference, float]] = []
    for field_name in ("full_name", "email", "phone"):
        field = getattr(profile, field_name)
        if field:
            evidence.append((field_name, field.evidence, field.uncertainty))
    for collection_name in ("skills", "experience", "education", "projects"):
        for index, item in enumerate(getattr(profile, collection_name)):
            evidence.append(
                (f"{collection_name}.{index}", item.evidence, item.uncertainty)
            )
    return evidence

