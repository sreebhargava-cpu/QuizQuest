import hashlib
import math
import re
import unicodedata
from dataclasses import asdict, dataclass
from datetime import date
from urllib.parse import urlparse

from quizquest.worlds import WORLD_BY_ID


def normalize(text: str) -> str:
    return " ".join(re.findall(r"\w+", unicodedata.normalize("NFKC", text).casefold()))


def fingerprint(text: str) -> str:
    return hashlib.sha256(normalize(text).encode()).hexdigest()


def cosine(a: list[float], b: list[float]) -> float:
    if not a or len(a) != len(b):
        return 0.0
    norm = math.sqrt(sum(v * v for v in a) * sum(v * v for v in b))
    return sum(x * y for x, y in zip(a, b)) / norm if norm else 0.0


@dataclass(frozen=True)
class Question:
    id: str
    world: str
    topic: str
    concept_id: str
    difficulty: int
    prompt: str
    options: list[str]
    answer: int
    explanation: str
    fact: str
    source_url: str
    source_title: str
    checked_on: str
    age_min: int = 6
    age_max: int = 15

    def validate(self):
        if self.world not in WORLD_BY_ID or type(self.difficulty) is not int or self.difficulty not in (1, 2, 3):
            raise ValueError("Unknown world or difficulty")
        if len(self.options) != 4 or len({normalize(o) for o in self.options}) != 4:
            raise ValueError("Questions need four distinct options")
        if type(self.answer) is not int or self.answer not in range(4):
            raise ValueError("Invalid correct answer")
        if not all(isinstance(s, str) and s.strip() for s in [self.id, self.topic, self.concept_id, self.prompt, self.explanation, self.fact, self.source_title, *self.options]):
            raise ValueError("Question content is missing")
        if len(self.prompt) > 350 or any(len(o) > 120 for o in self.options):
            raise ValueError("Question exceeds reading limits")
        parsed = urlparse(self.source_url)
        if parsed.scheme != "https" or not parsed.hostname or parsed.username:
            raise ValueError("A public HTTPS supporting source is required")
        checked = date.fromisoformat(self.checked_on)
        if checked > date.today():
            raise ValueError("Source check cannot be in the future")
        if not 6 <= self.age_min <= self.age_max <= 15:
            raise ValueError("Question is outside the supported age range")

    def public(self) -> dict:
        result = asdict(self)
        for key in ("answer", "explanation", "fact", "source_url", "source_title", "checked_on"):
            result.pop(key)
        return result
