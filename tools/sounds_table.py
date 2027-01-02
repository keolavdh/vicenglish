"""Letter sounds for the phonics tiles: each grapheme and sound the lessons use, the IPA the
Azure voice is given for the sound, and an example word that is spelt with that grapheme.
A tile plays "<sound> … <word>", e.g. "sss… sun". Keys match the lesson data: (gpc, "/sound/")."""

# sound label in the lesson data -> IPA ("uu" is the short oo in "book", which the department
# also writes as /oo/; tools/build_content.py tells the two apart) for Azure (en-AU voice)
PHONEMES = {
    "s": "s", "a": "æ", "th": "θ", "ch": "tʃ", "b": "b", "f": "f", "l": "l", "z": "z", "kw": "kw",
    "sh": "ʃ", "t": "t", "ng": "ŋ", "p": "p", "h": "h", "w": "w", "ks": "ks", "k": "k", "ae": "eɪ",
    "n": "n", "v": "v", "i": "ɪ", "y": "j", "m": "m", "d": "d", "ee": "iː", "g": "ɡ", "j": "dʒ",
    "e": "e", "o": "ɒ", "ie": "aɪ", "r": "ɹ", "u": "ʌ", "oe": "əʊ", "oo": "uː", "uu": "ʊ", "or": "ɔː",
    "ar": "ɑː", "oi": "ɔɪ", "ou": "aʊ", "er": "ɜː", "ear": "ɪə", "air": "eə",
}

# (grapheme, sound label) -> example word
WORDS = {
    ("s", "s"): "sun", ("ss", "s"): "hiss", ("c", "s"): "city",
    ("a", "a"): "ant",
    ("th", "th"): "thin",
    ("ch", "ch"): "chin", ("tch", "ch"): "catch", ("ch", "k"): "school", ("ch", "sh"): "chef",
    ("b", "b"): "bat",
    ("f", "f"): "fish", ("ff", "f"): "puff", ("ph", "f"): "phone",
    ("l", "l"): "log", ("ll", "l"): "bell", ("le", "l"): "table",
    ("z", "z"): "zip", ("zz", "z"): "buzz",
    ("qu", "kw"): "quick",
    ("sh", "sh"): "ship",
    ("t", "t"): "tap",
    ("ng", "ng"): "sing",
    ("p", "p"): "pin",
    ("h", "h"): "hat",
    ("w", "w"): "web", ("wh", "w"): "whale",
    ("x", "ks"): "fox",
    ("c", "k"): "cat", ("k", "k"): "kid", ("ck", "k"): "duck",
    ("ay", "ae"): "tray", ("ai", "ae"): "rain", ("eigh", "ae"): "eight", ("ea", "ae"): "great",
    ("n", "n"): "net", ("kn", "n"): "knee", ("gn", "n"): "gnome",
    ("v", "v"): "van",
    ("i", "i"): "pig",
    ("y", "y"): "yes", ("y", "ie"): "fly", ("y", "ee"): "happy",
    ("m", "m"): "mat", ("mb", "m"): "lamb",
    ("d", "d"): "dog",
    ("ee", "ee"): "bee", ("ea", "ee"): "team", ("ie", "ee"): "chief", ("ey", "ee"): "key",
    ("g", "g"): "gap", ("g", "j"): "gem",
    ("j", "j"): "jam", ("dge", "j"): "fudge",
    ("e", "e"): "egg", ("ea", "e"): "head",
    ("o", "o"): "pot",
    ("ie", "ie"): "pie", ("igh", "ie"): "night",
    ("r", "r"): "red", ("wr", "r"): "wrap",
    ("u", "u"): "cup",
    ("oa", "oe"): "boat", ("ow", "oe"): "snow",
    ("oo", "oo"): "moon", ("oo", "uu"): "book", ("ew", "oo"): "flew", ("ue", "oo"): "blue",
    ("or", "or"): "fork", ("ore", "or"): "more", ("aw", "or"): "saw", ("au", "or"): "sauce",
    ("ar", "ar"): "car",
    ("oi", "oi"): "coin", ("oy", "oi"): "toy",
    ("ou", "ou"): "cloud", ("ow", "ou"): "cow",
    ("er", "er"): "her", ("ir", "er"): "bird", ("ur", "er"): "hurt",
    ("ear", "ear"): "ear", ("eer", "ear"): "deer",
    ("air", "air"): "hair", ("are", "air"): "care",
}


def key(gpc, sound):
    """File name for a tile's clip, e.g. ('ai', '/ae/') -> 'ai-ae'."""
    return f"{gpc}-{sound.strip('/')}"
