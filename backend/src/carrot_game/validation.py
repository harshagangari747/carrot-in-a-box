"""Validation for human game messages."""

from __future__ import annotations

import re
from dataclasses import dataclass

WORD_PATTERN = re.compile(r"\b[\w]+(?:['’\-][\w]+)*\b", flags=re.UNICODE)


@dataclass(frozen=True)
class MessageValidationError(ValueError):
    code: str
    message: str
    word_count: int
    minimum_words: int
    maximum_words: int

    def __str__(self) -> str:
        return self.message


def count_words(text: str) -> int:
    return len(WORD_PATTERN.findall(text))


def validate_human_message(
    text: object,
    *,
    minimum_words: int = 4,
    maximum_words: int = 30,
    maximum_characters: int = 500,
) -> tuple[str, int]:
    if not isinstance(text, str):
        raise MessageValidationError(
            "INVALID_MESSAGE_TYPE",
            "Message must be text.",
            0,
            minimum_words,
            maximum_words,
        )

    normalized = " ".join(text.strip().split())
    word_count = count_words(normalized)

    if len(normalized) > maximum_characters:
        raise MessageValidationError(
            "CHARACTER_LIMIT_EXCEEDED",
            f"Message exceeds the {maximum_characters}-character limit.",
            word_count,
            minimum_words,
            maximum_words,
        )

    if word_count < minimum_words or word_count > maximum_words:
        raise MessageValidationError(
            "WORD_COUNT_OUT_OF_RANGE",
            (
                f"Your message contains {word_count} words. "
                f"Please use between {minimum_words} and {maximum_words} words."
            ),
            word_count,
            minimum_words,
            maximum_words,
        )

    return normalized, word_count
