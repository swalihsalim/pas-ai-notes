"""The shape every note must have. Pydantic checks the AI's reply against it."""
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_serializer, field_validator, model_validator

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class Part(BaseModel):
    model_config = ConfigDict(extra="forbid")  # reject fields we did not ask for


class Section(Part):
    heading: Text
    explanation: Text
    pages: list[int] = Field(max_length=30)


class Definition(Part):
    term: Text
    meaning: Text


class FormulaOrCode(Part):
    """The AI sends a list of lines, because it tends to lose line breaks inside text.
    The saved note holds the lines joined into one text."""
    title: Text
    content: list[str] = Field(min_length=1, max_length=60)

    @field_validator("content", mode="before")
    @classmethod
    def split_text(cls, value):
        return value.split("\n") if isinstance(value, str) else value

    @field_validator("content")
    @classmethod
    def must_not_be_blank(cls, lines):
        if not "".join(lines).strip():
            raise ValueError("content must not be blank")
        return lines

    @field_serializer("content")
    def join_lines(self, lines):
        return "\n".join(lines)


class ExamQuestion(Part):
    question: Text
    answer: Text


class MCQ(Part):
    question: Text
    options: list[Text] = Field(min_length=4, max_length=4)
    correct_index: int = Field(ge=0, le=3)  # 0 is the first option
    reason: Text

    @model_validator(mode="after")
    def options_must_differ(self):
        if len(set(self.options)) != 4:
            raise ValueError("the 4 options must all be different")
        return self


class Note(Part):
    summary: Text
    key_points: list[Text] = Field(min_length=2, max_length=10)
    sections: list[Section] = Field(min_length=1, max_length=10)
    definitions: list[Definition] = Field(max_length=10)
    formulas_or_code: list[FormulaOrCode] = Field(max_length=6)
    exam_questions: list[ExamQuestion] = Field(min_length=2, max_length=6)
    mcqs: list[MCQ] = Field(min_length=5, max_length=5)
    missing_or_unclear: list[Text] = Field(max_length=5)


def check_pages(note: Note, page_count: int) -> None:
    """Pydantic can't know how long the PDF is, so page numbers are checked here.

    page_count is 0 for pasted text, which has no pages.
    """
    for section in note.sections:
        if page_count == 0 and section.pages:
            raise ValueError("pages must be empty because the material has no page numbers")
        if page_count and not section.pages:
            raise ValueError(f"section '{section.heading}' needs at least one page number")
        for page in section.pages:
            if page_count and not 1 <= page <= page_count:
                raise ValueError(f"page {page} does not exist; use 1 to {page_count}")
