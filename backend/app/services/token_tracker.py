"""Utilities for tracking token usage and estimating cost."""
from dataclasses import dataclass, field
from app.core.config import get_settings

settings = get_settings()


@dataclass
class TokenUsage:
    input_tokens: int = 0
    output_tokens: int = 0
    stages: dict = field(default_factory=dict)  # stage_name -> {"in": int, "out": int}

    @property
    def total_tokens(self) -> int:
        return self.input_tokens + self.output_tokens

    @property
    def estimated_cost_usd(self) -> float:
        cost_in = (self.input_tokens / 1_000_000) * settings.input_cost_per_1m
        cost_out = (self.output_tokens / 1_000_000) * settings.output_cost_per_1m
        return round(cost_in + cost_out, 6)

    def add_stage(self, name: str, in_tokens: int, out_tokens: int):
        self.stages[name] = {"in": in_tokens, "out": out_tokens}
        self.input_tokens += in_tokens
        self.output_tokens += out_tokens

    def to_dict(self) -> dict:
        return {
            "input_tokens": self.input_tokens,
            "output_tokens": self.output_tokens,
            "total_tokens": self.total_tokens,
            "estimated_cost_usd": self.estimated_cost_usd,
            "stages": self.stages,
        }


def extract_usage_from_response(response) -> tuple[int, int]:
    """Extract token counts from a Gemini GenerateContentResponse."""
    try:
        meta = response.usage_metadata
        return meta.prompt_token_count or 0, meta.candidates_token_count or 0
    except Exception:
        return 0, 0
