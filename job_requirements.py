import re

from resume_structure import BULLET, ROLE


SKILL_ALIASES = {
    "deque axe": "axe devtools", "axe devtools": "deque axe",
    "salesforce crm": "salesforce", "hubspot crm": "hubspot",
    "microsoft excel": "excel", "ms excel": "excel",
    "microsoft power bi": "power bi",
    "google analytics 4": "ga4", "ga4": "google analytics 4",
}


def words(text):
    return re.findall(r"[\w+#.]+", text.casefold().strip())


def normalized(text):
    return " ".join(word.rstrip(".") for word in words(text))


def includes(text, phrase):
    candidate = normalized(phrase)
    return bool(candidate) and f" {candidate} " in f" {normalized(text)} "


REQUIRED_HEADINGS = {"required", "requirements", "qualifications", "must have", "basic qualifications",
                     "required qualifications", "minimum qualifications", "what we are looking for",
                     "what we're looking for", "what you bring"}
PREFERRED_HEADINGS = {"preferred", "preferred qualifications", "nice to have", "good to have",
                      "good to have (not required)", "bonus"}
POSTING_FOOTERS = {"tech stack", "how to apply", "benefits", "perks", "submission requirements"}
REQUIREMENT_PREFIX = re.compile(
    r"^(?:(?:you\s+)?(?:must (?:have|bring)|(?:will )?need(?: to have)?|should have)\s+|"
    r"(?:required|must-have|preferred|nice to have)\s*:\s*|"
    r"(?:we (?:require|expect))\s+)", re.I,
)
REQUIREMENT_SUFFIX = re.compile(r"\s+(?:(?:is|are)\s+)?(?:not required|required|preferred|a plus)\.?$", re.I)
REQUIRED_CUE = re.compile(r"^(?:(?:required|must-have)\s*:|(?:you\s+)?must\s+)|(?<!\bnot)\s+required\.?$", re.I)


def explicit_requirement(line):
    text = BULLET.sub("", line.strip(), count=1)
    return (REQUIREMENT_PREFIX.match(text) or REQUIREMENT_SUFFIX.search(text)
            or re.match(r"^\d+\+?\s+years?\s+(?:of\s+)?experience\b", text, re.I))


def qualification_heading(line):
    return " ".join(line.strip().strip("#*: ").casefold().replace("’", "'").split())


def has_qualification_heading(text):
    return any(qualification_heading(line) in REQUIRED_HEADINGS | PREFERRED_HEADINGS for line in text.splitlines())


def looks_like_posting(text):
    return has_qualification_heading(text) or any(explicit_requirement(line) for line in text.splitlines())


def posting_title(jd):
    title = next((line.strip() for line in jd.splitlines() if line.strip()), "")
    parts = title.split()
    if (0 < len(parts) <= 8 and (ROLE.fullmatch(parts[-1]) or parts[-1].casefold() in {"nurse", "physician", "therapist"})
            and not (BULLET.match(title) or explicit_requirement(title))):
        return title
    return ""


def qualification_lines(jd):
    lines = jd.splitlines()
    start = next((index for index, line in enumerate(lines)
                  if qualification_heading(line) in REQUIRED_HEADINGS), None)
    if start is None:
        clauses = []
        indent = None
        for line in lines:
            width = len(line) - len(line.lstrip())
            if BULLET.match(line):
                clauses.append(line.strip())
                indent = width
            elif line.strip() and indent is not None and width > indent:
                clauses[-1] += " " + line.strip()
            else:
                indent = None
                clauses.extend(re.split(r";|(?<=[.!?])\s+(?=[A-Z])", line.strip()))
        first = next((i for i, line in enumerate(clauses) if line), None)
        if first is not None and any(clauses[first + 1:]) and posting_title(clauses[first]):
            clauses.pop(first)
        preferred = any(qualification_heading(line) in PREFERRED_HEADINGS for line in clauses)
        explicit = [line for line in clauses if explicit_requirement(line)]
        context_lines = [line for line in clauses if re.match(
            r"^(?:about\b|apply\b|join\b|we\b|you will\b|who we are\b|benefits\b|location\s*:)", line, re.I,
        )]
        if (preferred or any(BULLET.match(line) for line in clauses)
                or any(REQUIRED_CUE.search(line) for line in explicit) or (explicit and context_lines)):
            optional = False
            for line in clauses:
                heading = qualification_heading(line)
                if heading in POSTING_FOOTERS or heading.startswith("why join "):
                    break
                if not line or heading == "about us":
                    optional = False
                    continue
                if heading in PREFERRED_HEADINGS:
                    optional = True
                    yield line
                elif explicit_requirement(line) or BULLET.match(line) or optional:
                    yield line
            return
        yield from clauses
        return
    # Long postings have introductory and application material outside the qualifications.
    pending = ""
    for raw in re.split(r"\n|(?<=\s)(?=[•●▪◦‣]\s)", "\n".join(lines[start:])):
        line = " ".join(raw.split())
        if not line:
            continue
        heading = qualification_heading(line)
        if heading in POSTING_FOOTERS or heading.startswith("why "):
            break
        if heading in REQUIRED_HEADINGS | PREFERRED_HEADINGS:
            if pending:
                yield pending
                pending = ""
            yield line
        elif BULLET.match(line) or line in {"•", "●", "▪", "◦", "‣"}:
            if pending:
                yield pending
            pending = line
        elif pending:
            pending += " " + line
        else:
            yield line
    if pending:
        yield pending


SKILL_PREFIX = re.compile(
    r"^(?:(?:hands-on |practical )?experience (?:with|in|using)|proficien(?:cy|t) in|"
    r"(?:(?:basic|working|foundational) )?(?:knowledge|understanding) of|"
    r"(?:basics|fundamentals) of|(?:basic )?familiarity with|familiar with)\s+", re.I,
)


def skill_expression(text):
    text = text.strip()
    either = re.match(r"^either\s+(?=.*\bor\b)", text, re.I)
    if either:
        text = text[either.end():]
    operators = {operator: [] for operator in (("or", "and") if either else ("and", "or"))}
    depth = 0
    first_close = None
    for token in re.finditer(r"\(|\)|(?<=\s)(?:and|or)(?=\s)", text, re.I):
        word = token[0].casefold()
        if word == "(":
            depth += 1
        elif word == ")":
            depth = max(0, depth - 1)
            if depth == 0 and first_close is None:
                first_close = token.end()
        elif depth == 0:
            operators[word].append(token.span())
    # Parentheses and "either" set scope. A bare alternative belongs to its nearest required group.
    for operator, cuts in operators.items():
        if cuts:
            parts = []
            start = 0
            for left, right in [*cuts, (len(text), len(text))]:
                parts.append(skill_expression(text[start:left]))
                start = right
            return operator, tuple(parts)
    if text.startswith("(") and first_close == len(text):
        return skill_expression(text[1:-1])
    return normalized(SKILL_PREFIX.sub("", text))


def skill_key(expression):
    if isinstance(expression, str):
        return expression
    operator, parts = expression
    return operator, frozenset(skill_key(part) for part in parts)


def skill_terms(expression):
    if isinstance(expression, str):
        return [expression] if expression else []
    return [term for part in expression[1] for term in skill_terms(part)]


def skill_evidence(expression, lines):
    if isinstance(expression, str):
        alias = SKILL_ALIASES.get(expression, expression)
        line = next((line for line, positive in lines
                     if expression and (f" {expression} " in positive or f" {alias} " in positive)), "")
        return bool(line), (line,) if line else ()
    operator, parts = expression
    hits = [skill_evidence(part, lines) for part in parts]
    if operator == "or":
        return max(hits, key=lambda hit: (hit[0], len(hit[1])))
    return all(supported for supported, _ in hits), tuple(dict.fromkeys(line for _, proof in hits for line in proof))


def requirements(jd):
    rows = {}
    preferred = False
    for line in qualification_lines(jd):
        line = BULLET.sub("", line.strip(), count=1)
        if not line:
            continue
        head = qualification_heading(line)
        if head in REQUIRED_HEADINGS:
            preferred = False
            continue
        if head in PREFERRED_HEADINGS:
            preferred = True
            continue
        if line.endswith(":") or len(line) > 350:
            continue
        option = REQUIREMENT_PREFIX.sub("", REQUIREMENT_SUFFIX.sub("", line))
        option = SKILL_PREFIX.sub("", option)
        options = re.split(r"\s+or\s+", option.strip(" ."), flags=re.I)
        optional = bool(re.search(r"\b(preferred|nice.to.have|optional|not required|a plus)\b", line, re.I))
        optional = optional or (preferred and not REQUIRED_CUE.search(line))
        key = skill_key(skill_expression(option.strip(" .")))
        if key not in rows or (rows[key][2] and not optional):
            rows[key] = (line, options, optional)
    items = list(rows.values())
    return sorted(items, key=lambda item: item[2])[:18] if len(items) > 18 else items
