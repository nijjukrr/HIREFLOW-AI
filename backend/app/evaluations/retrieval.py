import re
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.db.models import CriterionCategory, EvidenceSpan
from backend.app.evaluations.embedding import (
    EmbeddingProvider,
    cosine_similarity,
    default_embedding_provider,
    normalized_tokens,
)
from backend.app.resumes.extraction import INSTRUCTION_PATTERN

CATEGORY_PREFIXES = {
    CriterionCategory.skill: ("skills.",),
    CriterionCategory.experience: ("experience.",),
    CriterionCategory.education: ("education.",),
    CriterionCategory.project: ("projects.",),
    CriterionCategory.technical: ("skills.", "experience.", "projects."),
    CriterionCategory.domain: ("experience.", "projects.", "education."),
}
NEGATION_PATTERN = re.compile(
    r"\b(no|not|never|without|lack(?:ing|s|ed)?|unfamiliar|beginner|learning only)\b",
    re.IGNORECASE,
)


def normalized_phrase(text: str) -> str:
    return " ".join(normalized_tokens(text))


def contains_term(text: str, term: str) -> bool:
    text_tokens = normalized_tokens(text)
    term_tokens = normalized_tokens(term)
    if not term_tokens:
        return False
    width = len(term_tokens)
    return any(
        text_tokens[index : index + width] == term_tokens
        for index in range(len(text_tokens) - width + 1)
    )


@dataclass(frozen=True)
class RetrievedEvidence:
    span: EvidenceSpan
    match_type: str
    similarity: float
    exact_terms: tuple[str, ...]
    related_terms: tuple[str, ...]
    conflicting: bool


class EvidenceRetriever:
    def __init__(self, embeddings: EmbeddingProvider | None = None):
        self.embeddings = embeddings or default_embedding_provider()

    def retrieve(
        self,
        db: Session,
        *,
        organization_id: str,
        resume_version_id: str,
        category: CriterionCategory,
        description: str,
        terms: list[str],
        related_terms: list[str],
        limit: int = 5,
    ) -> list[RetrievedEvidence]:
        spans = list(
            db.scalars(
                select(EvidenceSpan).where(
                    EvidenceSpan.organization_id == organization_id,
                    EvidenceSpan.resume_version_id == resume_version_id,
                )
            )
        )
        query_vector = self.embeddings.embed_query(" ".join([description, *terms, *related_terms]))
        prefixes = CATEGORY_PREFIXES[category]
        results: list[RetrievedEvidence] = []
        for span in spans:
            if INSTRUCTION_PATTERN.search(span.snippet):
                continue
            exact = tuple(term for term in terms if contains_term(span.snippet, term))
            related = tuple(term for term in related_terms if contains_term(span.snippet, term))
            similarity = cosine_similarity(
                query_vector, self.embeddings.embed_document(span.snippet)
            )
            relevant_field = span.field_path.startswith(prefixes)
            if exact:
                match_type = "exact"
            elif related:
                match_type = "related"
            elif relevant_field and similarity >= 0.18:
                match_type = "semantic"
            elif relevant_field and category in {
                CriterionCategory.experience,
                CriterionCategory.education,
                CriterionCategory.project,
            }:
                match_type = "context"
            else:
                continue
            results.append(
                RetrievedEvidence(
                    span=span,
                    match_type=match_type,
                    similarity=similarity,
                    exact_terms=exact,
                    related_terms=related,
                    conflicting=bool(NEGATION_PATTERN.search(span.snippet) and (exact or related)),
                )
            )
        priority = {"exact": 4, "related": 3, "semantic": 2, "context": 1}
        return sorted(
            results,
            key=lambda item: (priority[item.match_type], item.similarity, -item.span.uncertainty),
            reverse=True,
        )[:limit]
