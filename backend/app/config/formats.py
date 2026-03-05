"""Format mode registry containing all NSDA events.

Enabled for MVP: OO, IX, USX, MX, EXC.
All other formats are listed but disabled ("Coming Soon").
"""

from typing import Optional

from app.models.schemas import FormatCategory, FormatMode, RubricDimension

# ---------------------------------------------------------------------------
# Helper: shorthand rubric-weight builder
# ---------------------------------------------------------------------------

_DIM = RubricDimension


def _weights(
    structure: float = 0.0,
    clarity: float = 0.0,
    evidence: float = 0.0,
    delivery: float = 0.0,
    rebuttal: float = 0.0,
) -> dict[str, float]:
    """Return a rubric-weight dict keyed by dimension *value* strings."""
    return {
        _DIM.STRUCTURE.value: structure,
        _DIM.CLARITY.value: clarity,
        _DIM.EVIDENCE.value: evidence,
        _DIM.DELIVERY.value: delivery,
        _DIM.REBUTTAL_READINESS.value: rebuttal,
    }


# ---------------------------------------------------------------------------
# Default rubric weights for disabled formats (equal weighting)
# ---------------------------------------------------------------------------
_DEFAULT_DEBATE_WEIGHTS = _weights(
    structure=0.20, clarity=0.20, evidence=0.20, delivery=0.15, rebuttal=0.25
)
_DEFAULT_SPEECH_CO_WEIGHTS = _weights(
    structure=0.25, clarity=0.25, evidence=0.20, delivery=0.25, rebuttal=0.05
)
_DEFAULT_SPEECH_INTERP_WEIGHTS = _weights(
    structure=0.20, clarity=0.25, evidence=0.10, delivery=0.40, rebuttal=0.05
)

# ---------------------------------------------------------------------------
# Full NSDA event catalog
# ---------------------------------------------------------------------------

FORMAT_MODES: list[FormatMode] = [
    # ── Debate ─────────────────────────────────────────────────────────────
    FormatMode(
        name="Public Forum",
        code="PF",
        category=FormatCategory.DEBATE,
        time_limit_seconds=480,
        rubric_weights=_DEFAULT_DEBATE_WEIGHTS,
        enabled=False,
    ),
    FormatMode(
        name="Lincoln-Douglas",
        code="LD",
        category=FormatCategory.DEBATE,
        time_limit_seconds=480,
        rubric_weights=_DEFAULT_DEBATE_WEIGHTS,
        enabled=False,
    ),
    FormatMode(
        name="Congressional Debate",
        code="Congress",
        category=FormatCategory.DEBATE,
        time_limit_seconds=180,
        rubric_weights=_DEFAULT_DEBATE_WEIGHTS,
        enabled=False,
    ),
    FormatMode(
        name="Big Questions",
        code="BQ",
        category=FormatCategory.DEBATE,
        time_limit_seconds=480,
        rubric_weights=_DEFAULT_DEBATE_WEIGHTS,
        enabled=False,
    ),
    FormatMode(
        name="Policy",
        code="CX",
        category=FormatCategory.DEBATE,
        time_limit_seconds=480,
        rubric_weights=_DEFAULT_DEBATE_WEIGHTS,
        enabled=False,
    ),
    FormatMode(
        name="World Schools Debate",
        code="WSD",
        category=FormatCategory.DEBATE,
        time_limit_seconds=480,
        rubric_weights=_DEFAULT_DEBATE_WEIGHTS,
        enabled=False,
    ),
    # ── Speech (Commentary & Original) ─────────────────────────────────────
    FormatMode(
        name="Extemporaneous Commentary",
        code="EXC",
        category=FormatCategory.SPEECH_COMMENTARY_ORIGINAL,
        time_limit_seconds=360,
        rubric_weights=_weights(
            structure=0.25, clarity=0.25, evidence=0.25, delivery=0.20, rebuttal=0.05
        ),
        enabled=True,
    ),
    FormatMode(
        name="Declamation",
        code="DEC",
        category=FormatCategory.SPEECH_COMMENTARY_ORIGINAL,
        time_limit_seconds=600,
        rubric_weights=_DEFAULT_SPEECH_CO_WEIGHTS,
        enabled=False,
    ),
    FormatMode(
        name="Expository",
        code="EXP",
        category=FormatCategory.SPEECH_COMMENTARY_ORIGINAL,
        time_limit_seconds=420,
        rubric_weights=_DEFAULT_SPEECH_CO_WEIGHTS,
        enabled=False,
    ),
    FormatMode(
        name="Impromptu",
        code="IMP",
        category=FormatCategory.SPEECH_COMMENTARY_ORIGINAL,
        time_limit_seconds=420,
        rubric_weights=_DEFAULT_SPEECH_CO_WEIGHTS,
        enabled=False,
    ),
    FormatMode(
        name="Informative Speaking",
        code="INF",
        category=FormatCategory.SPEECH_COMMENTARY_ORIGINAL,
        time_limit_seconds=600,
        rubric_weights=_DEFAULT_SPEECH_CO_WEIGHTS,
        enabled=False,
    ),
    FormatMode(
        name="International Extemporaneous Speaking",
        code="IX",
        category=FormatCategory.SPEECH_COMMENTARY_ORIGINAL,
        time_limit_seconds=420,
        rubric_weights=_weights(
            structure=0.25, clarity=0.25, evidence=0.25, delivery=0.20, rebuttal=0.05
        ),
        enabled=True,
    ),
    FormatMode(
        name="Mixed Extemporaneous Speaking",
        code="MX",
        category=FormatCategory.SPEECH_COMMENTARY_ORIGINAL,
        time_limit_seconds=420,
        rubric_weights=_weights(
            structure=0.25, clarity=0.25, evidence=0.25, delivery=0.20, rebuttal=0.05
        ),
        enabled=True,
    ),
    FormatMode(
        name="Original Oratory",
        code="OO",
        category=FormatCategory.SPEECH_COMMENTARY_ORIGINAL,
        time_limit_seconds=600,
        rubric_weights=_weights(
            structure=0.25, clarity=0.25, evidence=0.15, delivery=0.30, rebuttal=0.05
        ),
        enabled=True,
    ),
    FormatMode(
        name="Original Spoken Word Poetry",
        code="SW",
        category=FormatCategory.SPEECH_COMMENTARY_ORIGINAL,
        time_limit_seconds=360,
        rubric_weights=_DEFAULT_SPEECH_CO_WEIGHTS,
        enabled=False,
    ),
    FormatMode(
        name="Pro Con Challenge",
        code="PCC",
        category=FormatCategory.SPEECH_COMMENTARY_ORIGINAL,
        time_limit_seconds=360,
        rubric_weights=_DEFAULT_SPEECH_CO_WEIGHTS,
        enabled=False,
    ),
    FormatMode(
        name="United States Extemporaneous Speaking",
        code="USX",
        category=FormatCategory.SPEECH_COMMENTARY_ORIGINAL,
        time_limit_seconds=420,
        rubric_weights=_weights(
            structure=0.25, clarity=0.25, evidence=0.25, delivery=0.20, rebuttal=0.05
        ),
        enabled=True,
    ),
    # ── Speech (Interpretation) ────────────────────────────────────────────
    FormatMode(
        name="Dramatic Interpretation",
        code="DI",
        category=FormatCategory.SPEECH_INTERPRETATION,
        time_limit_seconds=600,
        rubric_weights=_DEFAULT_SPEECH_INTERP_WEIGHTS,
        enabled=False,
    ),
    FormatMode(
        name="Duo Interpretation",
        code="DUO",
        category=FormatCategory.SPEECH_INTERPRETATION,
        time_limit_seconds=600,
        rubric_weights=_DEFAULT_SPEECH_INTERP_WEIGHTS,
        enabled=False,
    ),
    FormatMode(
        name="Humorous Interpretation",
        code="HI",
        category=FormatCategory.SPEECH_INTERPRETATION,
        time_limit_seconds=600,
        rubric_weights=_DEFAULT_SPEECH_INTERP_WEIGHTS,
        enabled=False,
    ),
    FormatMode(
        name="Poetry",
        code="POE",
        category=FormatCategory.SPEECH_INTERPRETATION,
        time_limit_seconds=420,
        rubric_weights=_DEFAULT_SPEECH_INTERP_WEIGHTS,
        enabled=False,
    ),
    FormatMode(
        name="Program Oral Interpretation",
        code="POI",
        category=FormatCategory.SPEECH_INTERPRETATION,
        time_limit_seconds=600,
        rubric_weights=_DEFAULT_SPEECH_INTERP_WEIGHTS,
        enabled=False,
    ),
    FormatMode(
        name="Prose",
        code="PRO",
        category=FormatCategory.SPEECH_INTERPRETATION,
        time_limit_seconds=420,
        rubric_weights=_DEFAULT_SPEECH_INTERP_WEIGHTS,
        enabled=False,
    ),
    FormatMode(
        name="Storytelling",
        code="STO",
        category=FormatCategory.SPEECH_INTERPRETATION,
        time_limit_seconds=420,
        rubric_weights=_DEFAULT_SPEECH_INTERP_WEIGHTS,
        enabled=False,
    ),
]


# ---------------------------------------------------------------------------
# Lookup helpers
# ---------------------------------------------------------------------------

_FORMAT_BY_CODE: dict[str, FormatMode] = {fm.code: fm for fm in FORMAT_MODES}


def get_format_by_code(code: str) -> Optional[FormatMode]:
    """Return the FormatMode matching *code*, or ``None`` if not found."""
    return _FORMAT_BY_CODE.get(code)


def get_enabled_formats() -> list[FormatMode]:
    """Return only the FormatModes that are enabled for the current release."""
    return [fm for fm in FORMAT_MODES if fm.enabled]
