"""Property-based test for transcript round-trip serialization.

**Validates: Requirement 19.4**

For all valid Transcript objects, serializing to JSON then parsing back
SHALL produce an equivalent transcript object (round-trip property).
"""

import math

from hypothesis import given, settings
from hypothesis import strategies as st

from app.models.schemas import Transcript, TranscriptWord
from app.services.transcript_serde import parse, serialize

# ---------------------------------------------------------------------------
# Hypothesis strategies for generating valid Transcript objects
# ---------------------------------------------------------------------------

# Alphanumeric text with min_size=1 for session_id
session_id_strategy = st.text(
    alphabet=st.characters(whitelist_categories=("Ll", "Lu", "Nd")),
    min_size=1,
    max_size=50,
)

# Finite non-negative floats for timestamps
non_negative_finite_float = st.floats(min_value=0.0, max_value=1e6, allow_nan=False, allow_infinity=False)

# Strategy for a single TranscriptWord with valid timing
transcript_word_strategy = st.builds(
    TranscriptWord,
    word=st.text(min_size=0, max_size=100),
    start_time=non_negative_finite_float,
    end_time=non_negative_finite_float,
)

# Strategy for the words list (including empty)
words_strategy = st.lists(transcript_word_strategy, min_size=0, max_size=20)

# Strategy for metadata dict (str -> str, including empty)
metadata_strategy = st.dictionaries(
    keys=st.text(min_size=0, max_size=50),
    values=st.text(min_size=0, max_size=100),
    max_size=10,
)

# Full Transcript strategy
transcript_strategy = st.builds(
    Transcript,
    session_id=session_id_strategy,
    words=words_strategy,
    full_text=st.text(min_size=0, max_size=500),
    metadata=metadata_strategy,
)


# ---------------------------------------------------------------------------
# Property test
# ---------------------------------------------------------------------------


@given(transcript=transcript_strategy)
@settings(max_examples=200, deadline=None)
def test_roundtrip_parse_serialize_equals_original(transcript: Transcript) -> None:
    """Round-trip consistency: parse(serialize(t)) == t for any valid Transcript.

    **Validates: Requirement 19.4**
    """
    json_str = serialize(transcript)
    restored = parse(json_str)
    assert restored == transcript
