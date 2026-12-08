"""Turn French number words from TikTok captions into digits."""
import re
from text_to_num import alpha2digit

_WORDS = ("zéro un une deux trois quatre cinq six sept huit neuf dix onze douze treize quatorze quinze seize "
          "vingt vingts trente quarante cinquante soixante cent cents mille million millions milliard milliards").split()
_TOKEN = r"(?:%s)" % "|".join(sorted(_WORDS, key=len, reverse=True))
# A run of number words joined by spaces, hyphens or "et": "huit cent-soixante-et-onze".
_RUN = re.compile(rf"\b{_TOKEN}(?:(?:[\s-]+(?:et[\s-]+)?){_TOKEN})+\b", re.IGNORECASE)

def to_digits(text):
    text = re.sub(r"\bpour[\s-]+cent\b", "%", text, flags=re.IGNORECASE)
    text = _RUN.sub(lambda m: re.sub(r"[\s-]+", "-", m.group(0)), text)
    return alpha2digit(text, "fr")
