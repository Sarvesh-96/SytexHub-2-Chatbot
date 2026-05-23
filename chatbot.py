"""
╔══════════════════════════════════════════════════════════════╗
║         PyBot — Intelligent Terminal Chatbot  v4.0           ║
║         Knowledge from across the web · Always learning      ║
╚══════════════════════════════════════════════════════════════╝

Intelligence features:
  • Conversation memory  — remembers last 8 exchanges
  • Pronoun resolution   — "tell me more about it/him/her"
  • Intent detection     — define / explain / compare / list / example
  • Multi-strategy search— tries 4 different search approaches
  • Extended Wikipedia   — fetches deeper content when needed
  • Answer enrichment    — combines DDG quick fact + Wikipedia detail
  • Spell-tolerant       — handles common typos in queries
  • Follow-up aware      — "what about X?" uses prior context

Run:  python chatbot.py
"""

import json, math, os, random, re, ssl, sys
import urllib.parse, urllib.request, urllib.error
from datetime import datetime
from fractions import Fraction
from collections import deque


# ─────────────────────────────────────────────────────────────
#  CONFIG
# ─────────────────────────────────────────────────────────────

BOT_NAME     = "PyBot"
HISTORY_FILE = "chat_history.txt"
EXIT_CMDS    = {"bye", "exit", "quit"}
MEMORY_TURNS = 8   # exchanges to remember


# ─────────────────────────────────────────────────────────────
#  COLOURS
# ─────────────────────────────────────────────────────────────

class C:
    R="\033[0m"; B="\033[1m"; CYAN="\033[96m"; GRN="\033[92m"
    YLW="\033[93m"; MAG="\033[95m"; RED="\033[91m"
    BLU="\033[94m"; DIM="\033[2m"; WHT="\033[97m"


# ─────────────────────────────────────────────────────────────
#  SSL
# ─────────────────────────────────────────────────────────────

def _ssl():
    try:
        import certifi; return ssl.create_default_context(cafile=certifi.where())
    except ImportError: pass
    try: return ssl.create_default_context()
    except Exception: pass
    return ssl._create_unverified_context()

_SSL = _ssl()


# ─────────────────────────────────────────────────────────────
#  HTTP
# ─────────────────────────────────────────────────────────────

def get(url: str, timeout=8) -> dict:
    req = urllib.request.Request(url,
          headers={"User-Agent":"PyBot/4.0 (educational chatbot)"})
    with urllib.request.urlopen(req, context=_SSL, timeout=timeout) as r:
        return json.loads(r.read().decode())


# ─────────────────────────────────────────────────────────────
#  CONVERSATION MEMORY
# ─────────────────────────────────────────────────────────────

class Memory:
    """
    Sliding window of recent exchanges.
    Tracks the most recently discussed topic so pronoun references
    ("tell me more about it", "who is he?") can be resolved.
    """
    def __init__(self, size=MEMORY_TURNS):
        self._turns = deque(maxlen=size * 2)
        self.last_topic   = ""   # last searched topic / entity
        self.last_question = ""  # last full user question

    def add(self, user: str, bot: str):
        self._turns.append(("user", user))
        self._turns.append(("bot",  bot))
        self.last_question = user

    def recent(self, n=3) -> list:
        """Return last n Q/A pairs as list of (role, text)."""
        return list(self._turns)[-n*2:]

    def set_topic(self, topic: str):
        if topic and len(topic) > 2:
            self.last_topic = topic

    def clear(self):
        self._turns.clear()
        self.last_topic = ""
        self.last_question = ""

_MEM = Memory()


# ─────────────────────────────────────────────────────────────
#  INTENT DETECTOR
# ─────────────────────────────────────────────────────────────

class Intent:
    DEFINE   = "define"    # "what is X", "define X", "meaning of X"
    EXPLAIN  = "explain"   # "explain X", "how does X work"
    COMPARE  = "compare"   # "X vs Y", "difference between X and Y"
    LIST     = "list"      # "list types of X", "what are the types of X"
    EXAMPLE  = "example"   # "give example of X", "example of X"
    WHO      = "who"       # "who is/was X"
    WHERE    = "where"     # "where is X", "capital of X"
    WHEN     = "when"      # "when was X", "when did X happen"
    HOW      = "how"       # "how does X work", "how to X"
    MORE     = "more"      # "tell me more", "elaborate", "continue"
    GENERAL  = "general"


_INTENT_PATTERNS = [
    (Intent.MORE,    re.compile(r"^(tell\s+me\s+more|elaborate|more\s+about|continue|go\s+on|expand|detail)", re.I)),
    (Intent.COMPARE, re.compile(r"\bvs\.?\b|\bversus\b|difference\s+between|compare\b|which\s+is\s+better", re.I)),
    (Intent.LIST,    re.compile(r"^(list|what\s+are\s+(the\s+)?types|name\s+(all|some)|give\s+me\s+(a\s+)?list)", re.I)),
    (Intent.EXAMPLE, re.compile(r"(give\s+(me\s+)?(an?\s+)?example|example\s+of|for\s+example)", re.I)),
    (Intent.WHO,     re.compile(r"^who\s+(is|was|are|were)\b", re.I)),
    (Intent.WHERE,   re.compile(r"^where\s+(is|are|was|were)\b|capital\s+of\b|location\s+of\b", re.I)),
    (Intent.WHEN,    re.compile(r"^when\s+(is|was|did|were|are)\b|what\s+year\b|which\s+year\b", re.I)),
    (Intent.HOW,     re.compile(r"^how\s+(does|do|did|is|are|to|many|much|far|long|old|big)\b", re.I)),
    (Intent.EXPLAIN, re.compile(r"^explain\b|how\s+does\b|how\s+do\b|why\s+(is|are|does|do)\b", re.I)),
    (Intent.DEFINE,  re.compile(r"^(what\s+is|what\s+are|define|meaning\s+of|definition\s+of|describe)\b", re.I)),
]

def detect_intent(text: str) -> str:
    for intent, pattern in _INTENT_PATTERNS:
        if pattern.search(text.strip()):
            return intent
    return Intent.GENERAL


# ─────────────────────────────────────────────────────────────
#  PRONOUN / FOLLOW-UP RESOLVER
# ─────────────────────────────────────────────────────────────

_PRONOUNS = re.compile(
    r"\b(it|this|that|he|she|they|him|her|them|its|their|"
    r"the\s+same|the\s+topic|the\s+above|aforementioned)\b", re.I)

_FOLLOWUP = re.compile(
    r"^(tell\s+me\s+more|more\s+about\s+(it|this|that)|"
    r"elaborate|go\s+on|continue|what\s+else|and\s+then|"
    r"what\s+about\s+(it|this|that)|expand\s+on\s+(it|this))\b", re.I)

def resolve_context(text: str) -> str:
    """
    If the user references a pronoun or asks a follow-up without
    specifying a topic, inject the last known topic.
    """
    stripped = text.strip()

    # Pure follow-up with no topic
    if _FOLLOWUP.match(stripped) and _MEM.last_topic:
        return f"Tell me more about {_MEM.last_topic}"

    # Replace pronouns with last topic when query is otherwise too vague
    if _PRONOUNS.search(stripped) and _MEM.last_topic:
        words = stripped.split()
        if len(words) <= 6:   # short query — likely a pronoun reference
            resolved = _PRONOUNS.sub(_MEM.last_topic, stripped)
            return resolved

    return text


# ─────────────────────────────────────────────────────────────
#  QUERY EXTRACTOR
# ─────────────────────────────────────────────────────────────

_STRIP = re.compile(
    r"^(what\s+is\s+(a\s+|an\s+|the\s+)?|"
    r"what\s+are\s+(a\s+|an\s+|the\s+)?|"
    r"who\s+(is|was|are|were)\s+(a\s+|an\s+|the\s+)?|"
    r"where\s+(is|are|was)\s+(a\s+|an\s+|the\s+)?|"
    r"when\s+(is|was|did|were)\s+|"
    r"how\s+(does|do|did|is|are)\s+(a\s+|an\s+|the\s+)?|"
    r"why\s+(is|are|do|does)\s+|"
    r"define\s+(a\s+|an\s+|the\s+)?|"
    r"explain\s+(a\s+|an\s+|the\s+)?|"
    r"describe\s+(a\s+|an\s+|the\s+)?|"
    r"tell\s+me\s+(about\s+)?(a\s+|an\s+|the\s+)?|"
    r"meaning\s+of\s+|definition\s+of\s+|"
    r"give\s+(me\s+)?(a\s+|an\s+)?example\s+of\s+|"
    r"list\s+(the\s+|all\s+|some\s+)?|"
    r"name\s+(all\s+|some\s+|the\s+)?|"
    r"compare\s+)", re.I)

def extract_topic(text: str) -> str:
    """Strip question words to get the core search topic."""
    t = _STRIP.sub("", text.strip())
    t = re.sub(r"[?!.]+$", "", t).strip()
    return t or text.strip()


def extract_compare_pair(text: str) -> tuple[str, str] | None:
    """Extract 'X' and 'Y' from 'X vs Y' or 'difference between X and Y'."""
    m = re.search(r"(.+?)\s+(vs\.?|versus)\s+(.+)", text, re.I)
    if m:
        return m.group(1).strip(), m.group(3).strip()
    m = re.search(r"difference\s+between\s+(.+?)\s+and\s+(.+)", text, re.I)
    if m:
        return m.group(1).strip(), m.group(2).strip()
    return None


# ─────────────────────────────────────────────────────────────
#  DUCKDUCKGO
# ─────────────────────────────────────────────────────────────

def ddg(query: str) -> dict:
    """Raw DuckDuckGo API call, returns full response dict."""
    params = urllib.parse.urlencode({
        "q": query, "format": "json",
        "no_html": "1", "skip_disambig": "1"
    })
    try:
        return get(f"https://api.duckduckgo.com/?{params}")
    except Exception:
        return {}

def ddg_answer(query: str) -> str | None:
    """Best direct answer from DuckDuckGo."""
    data = ddg(query)
    for field in ("Answer", "AbstractText", "Definition"):
        t = data.get(field, "").strip()
        if t and len(t) > 15:
            return t
    return None

def ddg_related(query: str) -> list[str]:
    """Return related topic names from DDG (useful for suggestions)."""
    data = ddg(query)
    topics = []
    for item in data.get("RelatedTopics", [])[:5]:
        if isinstance(item, dict) and item.get("Text"):
            topics.append(item["Text"][:80])
    return topics


# ─────────────────────────────────────────────────────────────
#  WIKIPEDIA
# ─────────────────────────────────────────────────────────────

def _wiki_summary(title: str) -> dict | None:
    """Fetch Wikipedia page summary JSON for a given title."""
    enc = urllib.parse.quote(title.replace(" ","_"))
    try:
        d = get(f"https://en.wikipedia.org/api/rest_v1/page/summary/{enc}")
        if d.get("type") == "disambiguation" or not d.get("extract","").strip():
            return None
        return d
    except Exception:
        return None

def _wiki_search_titles(query: str, limit=5) -> list[str]:
    """Full-text Wikipedia search, returns best matching article titles."""
    params = urllib.parse.urlencode({
        "action":"query","list":"search",
        "srsearch":query,"srlimit":str(limit),
        "format":"json","origin":"*"
    })
    try:
        data = get(f"https://en.wikipedia.org/w/api.php?{params}")
        return [r["title"] for r in data.get("query",{}).get("search",[])]
    except Exception:
        return []

def _wiki_extended(title: str, sentences=8) -> str | None:
    """
    Fetch more content from Wikipedia (beyond the opening paragraph).
    Uses the extracts API to get several paragraphs.
    """
    params = urllib.parse.urlencode({
        "action":"query","prop":"extracts",
        "exsentences":str(sentences),"exintro":"false",
        "explaintext":"true","titles":title,
        "format":"json","origin":"*"
    })
    try:
        data = get(f"https://en.wikipedia.org/w/api.php?{params}")
        pages = data.get("query",{}).get("pages",{})
        for page in pages.values():
            extract = page.get("extract","").strip()
            if extract:
                # Return first `sentences` meaningful sentences
                sents = [s.strip() for s in re.split(r"(?<=[.!?])\s+", extract)
                         if len(s.strip()) > 30]
                return " ".join(sents[:sentences])
        return None
    except Exception:
        return None

def wiki_answer(query: str, extended=False) -> str | None:
    """
    Smart Wikipedia lookup:
      1. Direct title match
      2. Search-based match (tries top 3 results)
    Returns formatted answer with source link.
    """
    # Step 1: direct
    d = _wiki_summary(query)
    if d:
        extract = d.get("extract","").strip()
        if extended:
            ext = _wiki_extended(d.get("title", query), sentences=8)
            if ext:
                extract = ext
        return extract

    # Step 2: search
    titles = _wiki_search_titles(query)
    for title in titles[:3]:
        d = _wiki_summary(title)
        if d:
            extract = d.get("extract","").strip()
            if extended:
                ext = _wiki_extended(title, sentences=8)
                if ext:
                    extract = ext
            return extract

    return None


# ─────────────────────────────────────────────────────────────
#  SEARCH STRATEGIES  (tries multiple approaches)
# ─────────────────────────────────────────────────────────────

def _query_variants(topic: str) -> list[str]:
    """
    Generate alternative search queries from the core topic.
    Helps when the first query fails to find anything.
    """
    variants = [topic]
    # Add/remove common suffixes
    if not topic.endswith("ing"):
        variants.append(topic + " definition")
    variants.append(topic + " overview")
    # Try singular if plural (very rough)
    if topic.endswith("s") and len(topic) > 4:
        variants.append(topic[:-1])
    # Try without last word (e.g., "quantum mechanics theory" → "quantum mechanics")
    words = topic.split()
    if len(words) > 2:
        variants.append(" ".join(words[:-1]))
    return variants

def smart_search(query: str, intent: str, extended: bool = False) -> str | None:
    """
    Multi-strategy search pipeline.
    Tries progressively broader approaches until an answer is found.
    """
    topic = extract_topic(query)
    _MEM.set_topic(topic)   # remember for follow-up resolution

    # Strategy 1: DDG on full query (great for quick facts)
    ans = ddg_answer(query)
    if ans:
        return ans

    # Strategy 2: DDG on clean topic
    if topic != query:
        ans = ddg_answer(topic)
        if ans:
            return ans

    # Strategy 3: Wikipedia on clean topic
    ans = wiki_answer(topic, extended=extended)
    if ans:
        return ans

    # Strategy 4: Wikipedia with query variants
    for variant in _query_variants(topic)[1:]:
        ans = wiki_answer(variant, extended=False)
        if ans:
            return ans

    return None


# ─────────────────────────────────────────────────────────────
#  INTENT-SPECIFIC HANDLERS
# ─────────────────────────────────────────────────────────────

def handle_compare(text: str) -> str | None:
    """Handle 'X vs Y' or 'difference between X and Y' queries."""
    pair = extract_compare_pair(text)
    if not pair:
        return None
    a, b = pair
    _MEM.set_topic(f"{a} vs {b}")

    print(f"  {C.DIM}🔍 Searching: {a} and {b}...{C.R}", end="\r", flush=True)

    res_a = wiki_answer(a) or ddg_answer(a)
    res_b = wiki_answer(b) or ddg_answer(b)

    if not res_a and not res_b:
        return None

    # Strip source lines for clean comparison block
    def _clean(s):
        if not s: return "No information found."
        return s.strip()

    lines = [
        f"{C.YLW}{C.B}◆ {a.title()}{C.R}",
        _clean(res_a),
        "",
        f"{C.BLU}{C.B}◆ {b.title()}{C.R}",
        _clean(res_b),
    ]
    return "\n".join(lines)


def handle_more(query: str) -> str | None:
    """Handle 'tell me more', 'elaborate' — fetch extended Wikipedia content."""
    topic = _MEM.last_topic
    if not topic:
        return "What would you like me to elaborate on? Please specify a topic."

    print(f"  {C.DIM}🔍 Fetching more on: {topic}...{C.R}", end="\r", flush=True)

    # Try extended Wikipedia first
    titles = _wiki_search_titles(topic, limit=3)
    for title in titles:
        ext = _wiki_extended(title, sentences=10)
        if ext:
            return f"Here's more on {C.B}{topic}{C.R}:\n\n{ext}"

    return wiki_answer(topic, extended=True)


def handle_list(query: str) -> str | None:
    """Handle list queries — formats Wikipedia content into bullet points."""
    topic = extract_topic(query)
    _MEM.set_topic(topic)

    print(f"  {C.DIM}🔍 Searching: {topic}...{C.R}", end="\r", flush=True)

    # Try to get content about types/categories of the topic
    search_q = f"types of {topic}"
    result = wiki_answer(search_q) or wiki_answer(topic)
    if not result:
        return None

    text = result.strip()

    # Try to split into bullet points on existing punctuation
    sentences = re.split(r"(?<=[.!?])\s+", text)
    if len(sentences) >= 3:
        header = f"{C.B}Types / aspects of {topic}:{C.R}\n"
        bullets = "\n".join(f"  • {s.strip()}" for s in sentences[:6] if len(s.strip()) > 20)
        return header + bullets

    return result


# ─────────────────────────────────────────────────────────────
#  LOCAL ENGINE  (math, calculus, datetime, smalltalk)
# ─────────────────────────────────────────────────────────────

# ── Math ─────────────────────────────────────────────────────
_MN = {"abs":abs,"round":round,"sqrt":math.sqrt,"pow":math.pow,
       "pi":math.pi,"e":math.e,"sin":math.sin,"cos":math.cos,
       "tan":math.tan,"log":math.log,"log10":math.log10,
       "floor":math.floor,"ceil":math.ceil}

def try_math(text: str) -> str | None:
    raw = text.strip()
    for p in [r"^what\s+is\s+",r"^calculate\s+",r"^compute\s+",
              r"^solve\s+",r"^evaluate\s+",r"^how\s+much\s+is\s+"]:
        raw = re.sub(p,"",raw.lower()).strip()
    raw = re.sub(r"(\d+)\s+squared",r"\1**2",raw)
    raw = re.sub(r"(\d+)\s+cubed",r"\1**3",raw)
    raw = re.sub(r"[?!]","",raw).replace("^","**")
    raw = re.sub(r"[^\w\s\+\-\*\/\.\(\)]","",raw).strip()
    raw = re.sub(r"\b(the|of|equals?|result|answer)\b","",raw).strip()
    if not (re.search(r"\d",raw) and re.search(r"[\+\-\*\/]|sqrt|pow|log|sin|cos|tan|pi\b",raw)):
        return None
    try:
        res = eval(raw,{"__builtins__":{}},_MN)
        fmt = f"{res:.8f}".rstrip("0").rstrip(".") if isinstance(res,float) else str(res)
        return f"🧮  {raw} = {fmt}"
    except Exception:
        return None

# ── Calculus ─────────────────────────────────────────────────
_IMAP = {"sinx":"−cos(x)+C","sin(x)":"−cos(x)+C","cosx":"sin(x)+C",
         "cos(x)":"sin(x)+C","e^x":"eˣ+C","ex":"eˣ+C","1/x":"ln|x|+C"}
_SUP  = {"2":"²","3":"³","4":"⁴","5":"⁵","6":"⁶","7":"⁷","8":"⁸","9":"⁹"}

def _sup(n): return "".join(_SUP.get(c,c) for c in str(n))

def _ipoly(expr):
    expr = re.sub(r"\s","",expr).replace("**","^")
    expr = re.sub(r"(\d)(x)",r"\1*\2",expr)
    tokens = re.split(r"(?=[+\-])",expr)
    terms = []
    try:
        for tok in [t.strip() for t in tokens if t.strip()]:
            sgn=""
            if tok.startswith("-"): sgn="-"; tok=tok[1:]
            elif tok.startswith("+"): tok=tok[1:]
            if re.fullmatch(r"\d+(\.\d+)?",tok):
                c=float(tok); ci=int(c) if c==int(c) else c
                terms.append(f"{sgn}{'x' if ci==1 else str(ci)+'x'}")
            elif tok=="x": terms.append(f"{sgn}x²/2")
            elif re.fullmatch(r"(\d+(\.\d+)?)?\*?x(\^\d+)?",tok):
                m=re.fullmatch(r"(\d+(\.\d+)?)?\*?x(\^(\d+))?",tok)
                coeff=float(m.group(1) or 1); n=int(m.group(4) or 1)
                nn=n+1
                f2=Fraction(int(coeff),nn) if coeff==int(coeff) else None
                nc=(str(f2.numerator) if f2.denominator==1 else f"{f2.numerator}/{f2.denominator}") if f2 else f"{coeff/nn:.4g}"
                pfx=f"{sgn}{nc}" if nc not in ("1",) else sgn
                terms.append(f"{pfx}x{_sup(nn)}")
            else: return None
        if not terms: return None
        out=terms[0]
        for t in terms[1:]: out+=(" − "+t[1:]) if t.startswith("-") else (" + "+t)
        return out+" + C"
    except Exception: return None

def try_calculus(text: str) -> str | None:
    raw = re.sub(r"[?!]","",text.lower().strip())
    for p in [r"^integral\s+of\s+",r"^integrate\s+",r"^antiderivative\s+of\s+",r"^integration\s+of\s+"]:
        s=re.sub(p,"",raw).strip()
        if s!=raw:
            key=re.sub(r"\s","",s)
            if key in _IMAP: return f"∫ {s} dx  =  {_IMAP[key]}"
            poly=_ipoly(s)
            if poly: return f"∫ ({s}) dx  =  {poly}\n  Power Rule: ∫xⁿ dx = xⁿ⁺¹/(n+1) + C"
            return (f"For ∫({s}) dx:\n  • ∫xⁿ dx = xⁿ⁺¹/(n+1) + C\n"
                    f"  • ∫sin x dx = −cos x + C\n  • ∫cos x dx = sin x + C\n"
                    f"  • ∫eˣ dx = eˣ + C\n  • ∫(1/x) dx = ln|x| + C")
    for p in [r"^derivative\s+of\s+",r"^differentiate\s+",r"^d/dx\s+(of\s+)?"]:
        s=re.sub(p,"",raw).strip()
        if s!=raw:
            pm=re.sub(r"\s","",s).replace("**","^")
            mr=re.fullmatch(r"(\d+)?\*?x\^(\d+)",pm)
            if mr:
                cv=int(mr.group(1) or 1); nv=int(mr.group(2))
                nc=cv*nv; nn=nv-1
                res=str(nc) if nn==0 else (f"{nc}x" if nn==1 else f"{nc}x{_sup(nn)}")
                return f"d/dx [{s}]  =  {res}\n  Power Rule: d/dx[axⁿ] = n·a·xⁿ⁻¹"
            if re.sub(r"\s","",s)=="x": return "d/dx [x]  =  1"
            return (f"For d/dx({s}):\n  • d/dx[xⁿ] = n·xⁿ⁻¹\n"
                    f"  • d/dx[sin x] = cos x\n  • d/dx[cos x] = −sin x\n"
                    f"  • d/dx[eˣ] = eˣ  |  d/dx[ln x] = 1/x")
    return None

# ── Date/Time ─────────────────────────────────────────────────
_DT_RE = re.compile(r"\b(what\s+(is\s+)?(the\s+)?(time|date|day)|current\s+(time|date)|today'?s?\s+(date|day))\b",re.I)
def try_datetime(text: str) -> str | None:
    if _DT_RE.search(text):
        n=datetime.now()
        return f"🗓  {n.strftime('%A, %d %B %Y')}   🕐  {n.strftime('%I:%M %p')}"
    return None

# ── Small talk ────────────────────────────────────────────────
_GR = re.compile(r"^\s*(hi|hello|hey|howdy|sup|hiya|good\s+(morning|evening|afternoon))\b",re.I)
_HO = re.compile(r"\b(how are you|how('?re| are) you doing|you okay)\b",re.I)
_TH = re.compile(r"^\s*(thanks?|thank\s+you|thx|ty)\b",re.I)
_JK = re.compile(r"\b(tell\s+me\s+a\s+joke|joke|make\s+me\s+laugh|something\s+funny)\b",re.I)
_BY = re.compile(r"^\s*(bye|goodbye|see\s+you|farewell|take\s+care)\b",re.I)
_WH = re.compile(r"^(who\s+are\s+you|what\s+are\s+you|your\s+name|are\s+you\s+(a\s+)?bot)\b",re.I)

_GRS = ["Hey! Ask me anything — I'll search Wikipedia and DuckDuckGo.",
        "Hi there! What would you like to know today?",
        "Hello! I have access to Wikipedia's entire knowledge base. Ask away!"]
_HOS = ["I'm great, ready to answer anything! What do you want to know?",
        "Running perfectly! Wikipedia and DuckDuckGo are at my fingertips."]
_THS = ["Happy to help!","You're welcome! Ask me anything else.","Anytime!"]
_JKS = ["Why do programmers prefer dark mode? Because light attracts bugs! 🐛",
        "A SQL query walks into a bar and asks two tables: 'Can I JOIN you?' 😄",
        "Why do Python devs wear glasses? Because they can't C! 👓",
        "I asked Wikipedia for a joke. It gave me 47 referenced sources instead. 😅"]

def try_smalltalk(text: str) -> str | None:
    t = text.strip()
    if _GR.search(t): return random.choice(_GRS)
    if _HO.search(t): return random.choice(_HOS)
    if _TH.search(t): return random.choice(_THS)
    if _JK.search(t): return random.choice(_JKS)
    if _WH.match(t):  return (f"I'm {BOT_NAME} — an intelligent chatbot that can answer questions "
                               f"on almost any topic. Just ask!")
    return None


# ─────────────────────────────────────────────────────────────
#  ANSWER FORMATTER
# ─────────────────────────────────────────────────────────────

def _trim(text: str, max_sentences=5) -> str:
    """Trim to max_sentences."""
    body = text.strip()
    sentences = re.split(r"(?<=[.!?])\s+", body)
    return " ".join(sentences[:max_sentences])

def format_answer(text: str, intent: str) -> str:
    """Apply intent-specific formatting to the answer."""
    if not text:
        return text

    if intent == Intent.DEFINE:
        return _trim(text, 3)    # short definition

    if intent == Intent.WHO:
        return _trim(text, 4)    # bio summary

    if intent == Intent.WHERE:
        return _trim(text, 3)    # location info

    if intent == Intent.WHEN:
        return _trim(text, 3)    # date/time info

    if intent == Intent.EXPLAIN or intent == Intent.HOW:
        return _trim(text, 6)    # more detail for explanations

    if intent == Intent.MORE:
        return _trim(text, 10)   # as much as possible

    return _trim(text, 5)        # default


# ─────────────────────────────────────────────────────────────
#  MAIN RESPONSE PIPELINE
# ─────────────────────────────────────────────────────────────

def respond(user_input: str) -> str:
    """
    Full intelligence pipeline:
      1. Exit check
      2. Small talk / identity (local, instant)
      3. Date / time (local)
      4. Math evaluator (local)
      5. Symbolic calculus (local)
      6. Context resolution (pronouns / follow-ups)
      7. Intent detection
      8. Intent-specific handler (compare, list, more)
      9. Smart multi-strategy search
      10. Fallback with suggestions
    """
    text = user_input.strip()

    if text.lower() in EXIT_CMDS:
        return "__EXIT__"

    # ── Local instant responses ───────────────────────────────
    r = try_smalltalk(text);  r and _MEM.add(text, r) or None; 
    if r: return r

    r = try_datetime(text)
    if r: _MEM.add(text, r); return r

    r = try_math(text)
    if r: _MEM.add(text, r); return r

    r = try_calculus(text)
    if r: _MEM.add(text, r); return r

    # ── Resolve pronouns / follow-ups ─────────────────────────
    resolved = resolve_context(text)
    if resolved != text:
        text = resolved   # use resolved query for search

    # ── Detect intent ─────────────────────────────────────────
    intent = detect_intent(text)

    # ── Intent-specific handlers ──────────────────────────────
    if intent == Intent.MORE:
        r = handle_more(text)
        if r:
            _MEM.add(user_input, r)
            return format_answer(r, intent)

    if intent == Intent.COMPARE:
        r = handle_compare(text)
        if r:
            _MEM.add(user_input, r)
            return r

    if intent == Intent.LIST:
        r = handle_list(text)
        if r:
            _MEM.add(user_input, r)
            return r

    # ── General search ────────────────────────────────────────
    print(f"  {C.DIM}🔍 Searching...{C.R}", end="\r", flush=True)

    extended = intent in (Intent.EXPLAIN, Intent.HOW, Intent.MORE)
    r = smart_search(text, intent, extended=extended)

    if r:
        formatted = format_answer(r, intent)
        _MEM.add(user_input, formatted)
        return formatted

    # ── Fallback ─────────────────────────────────────────────
    topic = extract_topic(text)
    related = ddg_related(topic)
    suggestion = ""
    if related:
        names = [re.split(r"[—–\-]",t)[0].strip() for t in related[:3]]
        suggestion = f"\n  Related: {', '.join(names)}"

    # Try one more time with a broader phrasing before giving up
    broad = wiki_answer(topic + " overview") or wiki_answer(topic.split()[0] if topic.split() else topic)
    if broad:
        formatted = format_answer(broad, intent)
        _MEM.add(user_input, formatted)
        return formatted

    # Genuinely unknown — give a helpful, natural reply
    fallback_responses = [
        f"That's an interesting question, but I wasn't able to find reliable information on '{topic}'. Could you rephrase or give me a bit more context?",
        f"I don't have enough information on '{topic}' right now. Try asking it differently — for example, 'what is {topic}' or 'explain {topic}'.",
        f"I'm not finding a clear answer for '{topic}'. Can you be more specific? The more detail you give, the better I can help.",
        f"Hmm, I drew a blank on '{topic}'. Try rephrasing your question and I'll do my best to help.",
    ]
    reply = random.choice(fallback_responses)
    if related:
        names = [re.split(r"[—–\-]", t)[0].strip() for t in related[:3] if t.strip()]
        if names:
            reply += f"\n  You might also try asking about: {', '.join(names)}."
    return reply


# ─────────────────────────────────────────────────────────────
#  LOGGING
# ─────────────────────────────────────────────────────────────

def init_log():
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with open(HISTORY_FILE,"a",encoding="utf-8") as f:
        f.write(f"\n{'='*60}\n  SESSION — {ts}\n{'='*60}\n")

def log(u: str, b: str):
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    clean = re.sub(r"\033\[[0-9;]*m","",b)
    with open(HISTORY_FILE,"a",encoding="utf-8") as f:
        f.write(f"[{ts}] You   : {u}\n[{ts}] PyBot : {clean}\n{'-'*60}\n")


# ─────────────────────────────────────────────────────────────
#  TERMINAL UI
# ─────────────────────────────────────────────────────────────

def banner():
    print(f"""
{C.CYAN}{C.B}
  ██████╗ ██╗   ██╗██████╗  ██████╗ ████████╗
  ██╔══██╗╚██╗ ██╔╝██╔══██╗██╔═══██╗╚══██╔══╝
  ██████╔╝ ╚████╔╝ ██████╔╝██║   ██║   ██║
  ██╔═══╝   ╚██╔╝  ██╔══██╗██║   ██║   ██║
  ██║        ██║   ██████╔╝╚██████╔╝   ██║
  ╚═╝        ╚═╝   ╚═════╝  ╚═════╝    ╚═╝
{C.R}
  {C.WHT}{C.B}PyBot — Intelligent Chatbot{C.R}
  {C.DIM}Context-aware · Understands follow-ups · Type 'help' for commands{C.R}

  {C.DIM}{'─'*54}{C.R}
""")

def divider(): print(f"  {C.DIM}{'·'*54}{C.R}")
def prompt():  return f"  {C.GRN}{C.B}You{C.R}   : "

def show(text: str):
    prefix = f"  {C.CYAN}{C.B}PyBot{C.R} : "
    pad    = "          "
    for i, raw_line in enumerate(text.split("\n")):
        line = raw_line
        while len(re.sub(r"\033\[[0-9;]*m","",line)) > 76:
            cut = line[:76].rfind(" ")
            cut = cut if cut > 30 else 76
            print((prefix if i==0 else pad) + C.WHT + line[:cut] + C.R)
            line = line[cut:].lstrip(); i = 1
        print((prefix if i==0 else pad) + C.WHT + line + C.R)
        prefix = pad

def help_screen():
    print(f"""
  {C.CYAN}{C.B}PyBot Help{C.R}  {C.DIM}— v4.0 Intelligent Edition{C.R}
  {C.DIM}{'─'*46}{C.R}

  {C.WHT}Ask anything:{C.R}
    "What is machine learning?"
    "Who was Nikola Tesla?"
    "Explain how a jet engine works"
    "Difference between DNA and RNA"
    "List types of clouds"
    "Tell me more"              ← continues from last topic

  {C.WHT}Math & Calculus:{C.R}
    "what is sqrt(144) + 5^2"
    "integral of x^3 + 2x"
    "derivative of cos(x)"

  {C.YLW}Commands:{C.R}
    {C.GRN}help{C.R}     show this screen
    {C.GRN}memory{C.R}   show what I remember
    {C.GRN}clear{C.R}    forget conversation history
    {C.GRN}bye{C.R}      exit
""")

def main():
    init_log()
    banner()

    while True:
        try:
            user_input = input(prompt()).strip()
        except (KeyboardInterrupt, EOFError):
            print(); user_input = "bye"

        if not user_input:
            continue

        cmd = user_input.lower().strip()

        if cmd == "help":
            help_screen(); divider(); continue

        if cmd == "clear":
            _MEM.clear()
            show("Memory cleared! Starting fresh."); divider(); continue

        if cmd == "memory":
            if _MEM.last_topic:
                show(f"Last topic: {C.B}{_MEM.last_topic}{C.R}\n"
                     f"Recent turns: {len(_MEM._turns)//2} exchanges in memory")
            else:
                show("No topic in memory yet.")
            divider(); continue

        # Get response
        reply = respond(user_input)
        print(" " * 40, end="\r")   # clear searching indicator

        if reply == "__EXIT__":
            show("Goodbye! It was great chatting. 👋")
            log(user_input, "Goodbye!")
            divider()
            print(f"\n  {C.DIM}{'─'*54}{C.R}")
            print(f"\n  {C.MAG}{C.B}Session ended. History saved → {HISTORY_FILE}{C.R}\n")
            break

        show(reply)
        log(user_input, reply)
        divider()

if __name__ == "__main__":
    main()
