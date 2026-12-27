"""Shared generators for delimiter-separated text."""

from hypothesis import strategies as st

# Keep the separator unambiguous and stay within a single NUL-free formatparse line.
field_text = st.text(st.characters(exclude_characters="|\n\x00", codec="utf-8"), max_size=40)
padding = st.text(alphabet=" \t\r\u00a0\u2003\u3000", max_size=5)
