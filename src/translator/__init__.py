"""translator: Chinglish vocab-gap pipeline.

Records of "Chinglish" (code-switched English + Mandarin) speech are
transcribed locally with whisper.cpp, analyzed by Claude to find the
specific Mandarin vocabulary/grammar gaps the speaker fell back to
English for, and turned into a spaced-repetition study deck.
"""

__version__ = "0.1.0"
