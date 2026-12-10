"""Derive readable resume sections from their editable source text."""

import re

SECTION_ALIASES = {
    "experience": {"experience", "work experience", "professional experience", "employment history", "work history"},
    "education": {"education", "academic background", "education and training", "technical education"},
    "skills": {"skills", "technical skills", "core competencies", "quality systems"},
    "summary": {"summary", "profile", "objective", "career objectives", "professional summary", "overview"},
    "projects": {"projects", "selected documentation", "research and community work", "selected improvement"},
    "text": {"certifications", "awards", "achievements", "key achievements", "publications", "languages",
             "volunteering", "professional development", "interests"},
}
SECTION_HEADINGS = {alias.replace(" ", ""): kind for kind, aliases in SECTION_ALIASES.items() for alias in aliases}
SECTION_SUFFIXES = {
    "experience": "experience", "education": "education", "skills": "skills", "tools": "skills",
    "summary": "summary", "profile": "summary", "projects": "projects", "project": "projects",
}
CAMEL_BOUNDARY = re.compile(r"(?<=[a-z])(?=[A-Z])")
NAME_JOINERS = {"and", "at", "de", "for", "in", "of", "the", "&"}


def confirmed_statement(fact):
    statement = re.split(r"[.!?](?=\s|$)", fact.strip(), maxsplit=1)[0]
    match = re.fullmatch(
        r"(?:yes[, ]+)?(?:I\s+)?((?:owned|led|managed|spearheaded|originated|pioneered|built|measured|"
        r"contributed|supported|helped|reduced|increased|improved|saved|cut|lowered|raised)\s+[^\r\n]{1,220})",
        statement, re.I,
    )
    if not match:
        return ""
    statement = match[1].strip()
    return statement[0].upper() + statement[1:] + "."


def section_kind(title):
    """Classify an isolated section heading; return None for ordinary content."""
    words = CAMEL_BOUNDARY.sub(" ", title.rstrip().removesuffix(":")).split()
    normalized = "".join(words).casefold()
    if normalized in SECTION_HEADINGS:
        return SECTION_HEADINGS[normalized]
    if (2 <= len(words) <= 5 and words[0][0].isupper()
            and all((word.isalpha() and word[0].isupper()) or word in NAME_JOINERS for word in words)
            and not has_name_marker(QUALIFICATION, title.strip())):
        return SECTION_SUFFIXES.get(words[-1].casefold())
    return None

YEAR = r"(?:19|20)\d{2}"
MONTH = r"Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?"
DAY = r"(?:0?[1-9]|[12]\d|3[01])"
DATE = rf"(?:(?:{DAY}\s+)?(?:{MONTH})\.?\s*|(?:0?[1-9]|1[0-2])[/.-])?{YEAR}"
RANGE = rf"{DATE}(?:\s*(?:[-–—]|\bto\b)\s*(?:{DATE}|present|current|now|ongoing))?"
DATE_LINE = re.compile(rf"{RANGE}", re.IGNORECASE)
DATE_SUFFIX = re.compile(rf"(?:\s+|[,|]\s*)(?:\((?P<wrapped>{RANGE})\)|(?P<dates>{RANGE}))$", re.IGNORECASE)

BULLET = re.compile(r"^\s*(?:[•●▪◦‣]\s*|(?:[*–—-]|\d{1,3}[.)])\s+)")
HEAD_SEPARATOR = re.compile(r"\s*\|\s*|\s+[-–—·•]\s+")
ROLE = re.compile(
    r"\b(?:engineer|developer|designer|analyst|manager|director|consultant|intern|associate|"
    r"assistant|specialist|coordinator|officer|lead|architect|scientist|researcher|administrator|"
    r"producer|editor|teacher|writer|founder|owner|accountant|supervisor|technician|representative|"
    r"executive|strategist|marketer|fellow|recruiter|student|planner|registrar|educator|apprentice|president|advisor)\b",
    re.IGNORECASE,
)
EMPLOYER = re.compile(
    r"\b(?:co\.?|inc\.?|corp\.?|ltd\.?|llc|llp|limited|gmbh|pvt\.?|plc|"
    r"agency|association|center|centre|foundation|group|lab|labs|network|studio)$", re.IGNORECASE,
)
QUALIFICATION = re.compile(
    r"^(?:pass \d{1,2}(?:th|st|nd|rd)\b|bachelor|master|doctor(?:ate)?|diploma|associate|certificate|high school|"
    r"b\.?\s?(?:a|ba|fa|sc|s|tech|e|com|eng)|m\.?\s?(?:a|fa|sc|s|tech|e|com|eng|ba|ca)|"
    r"ph\.?d|ged|a\.?s|a\.?a\.?s?)\b|^(?:B[AS]|M[AS])(?=in\s*(?-i:[A-Z]))", re.IGNORECASE,
)
INSTITUTION = re.compile(r"\b(?:university|college|institute|school|polytechnic|academy)\b", re.IGNORECASE)
RESPONSIBILITY = re.compile(
    r"^(?:built|created|developed|supported|wrote|managed|led|designed|assisted|worked|"
    r"delivered|implemented|improved|coordinated|responsible|maintained|reduced|increased|"
    r"conducted|owned|launched|oversaw|collaborated|partnered)\b|\bwith (?:a|an|the|our|their)\b|[!?]$",
    re.IGNORECASE,
)
SENTENCE_END = re.compile(r"[a-z]{3}\.$", re.IGNORECASE)
WORK_ARRANGEMENTS = {"remote", "hybrid", "on-site", "onsite", "contract", "full time", "part time"}
SKILL_GROUP = re.compile(r"(?P<label>[\w][\w /&+#.()\-]{0,55}):\s+(?P<items>.+)")
SKILL_SEPARATOR = re.compile(r"[,;|·•]")
SKILL_PROSE = re.compile(
    r"^(?:no\b|not\b|learning\b|interested\b|familiar\b|experience with\b|currently\b|looking\b)|[.!?]$",
    re.IGNORECASE,
)


def split_date_suffix(line):
    match = DATE_SUFFIX.search(line)
    if match is None:
        return line, ""
    text = line[:match.start()].rstrip(" ,|–—")
    return text.removesuffix(" -").rstrip(), match["wrapped"] or match["dates"]


def date_details(line):
    parts = re.split(r"\s*[|\t]\s*", line.strip(), maxsplit=1)
    if DATE_LINE.fullmatch(parts[0]):
        return parts[0], parts[1] if len(parts) == 2 else ""
    if len(parts) == 2 and DATE_LINE.fullmatch(parts[1]):
        return parts[1], parts[0]
    return None


def has_name_marker(pattern, line):
    return pattern.search(CAMEL_BOUNDARY.sub(" ", line)) is not None


def role_qualifier(text):
    return text.casefold() in WORK_ARRANGEMENTS | {"intern", "internship"}


def header_fields(line, title_pattern, organization_pattern):
    if not line or BULLET.match(line) or RESPONSIBILITY.search(line) or len(line) > 180:
        return None
    if SENTENCE_END.search(line) and not has_name_marker(organization_pattern, line):
        return None

    line, dates = split_date_suffix(line)

    parts = HEAD_SEPARATOR.split(line)
    if (len(parts) == 2 and role_qualifier(parts[1]) and "|" not in line
            and has_name_marker(title_pattern, parts[0])):
        return line, "", dates
    if len(parts) == 1:
        parts = re.split(r"\s+(?:at|@)\s+", line, maxsplit=1, flags=re.IGNORECASE)
    if len(parts) == 1 and ", " in line:
        parts = line.split(", ", maxsplit=1)

    if len(parts) == 1:
        field = parts[0]
        if has_name_marker(title_pattern, field):
            return field, "", dates
        if has_name_marker(organization_pattern, field) and dates:
            return "", field, dates
    if len(parts) == 2 and all(parts):
        first, second = parts
        first_title, second_title = has_name_marker(title_pattern, first), has_name_marker(title_pattern, second)
        if first_title and not second_title:
            return first, second, dates
        if second_title and not first_title:
            return second, first, dates
    return None


def organization_details(line, pattern, dated):
    if not line or BULLET.match(line) or RESPONSIBILITY.search(line):
        return None
    line, dates = split_date_suffix(line)
    name = line.split(" (", 1)[0].rstrip()
    if has_name_marker(pattern, name):
        return line, dates
    words = line.split()
    if ((dated or dates) and 1 <= len(words) <= 6 and line.casefold() not in WORK_ARRANGEMENTS
            and not any(char in line for char in "|:;!?") and words[0][0].isupper()
            and all(word[0].isupper() or word in NAME_JOINERS for word in words)):
        return line, dates
    return None


def entry_header(lines, index, title_pattern, organization_pattern):
    line = lines[index].strip()
    following = lines[index + 1].strip() if index + 1 < len(lines) else ""
    third_is_date = index + 2 < len(lines) and date_details(lines[index + 2]) is not None
    fields = header_fields(line, title_pattern, organization_pattern)
    if fields is None or not fields[0]:
        organization = organization_details(line, organization_pattern, third_is_date)
        next_fields = header_fields(following, title_pattern, organization_pattern)
        if (organization and next_fields and next_fields[0] and not next_fields[1]
                and (not organization[1] or not next_fields[2])):
            return (next_fields[0], organization[0], next_fields[2] or organization[1]), 2
    if fields and fields[0] and not fields[1] and not has_name_marker(title_pattern, following):
        organization = organization_details(following, organization_pattern, third_is_date)
        if organization and (not organization[1] or not fields[2]):
            return (fields[0], organization[0], fields[2] or organization[1]), 2
    return fields, 1


def structured_entries(lines, title_pattern, organization_pattern):
    entries = []
    active = None
    index = 0
    while index < len(lines):
        line = lines[index].strip()
        fields, consumed = entry_header(lines, index, title_pattern, organization_pattern)
        if fields and not fields[2] and index + consumed < len(lines):
            if adjacent := date_details(lines[index + consumed]):
                dates, location = adjacent
                fields = (*fields[:2], f"{dates}\n{location}" if location else dates)
                consumed += 1
        if fields:
            title, organization, dates = fields
            dates, _, location = dates.partition("\n")
            active = {"title": title, "organization": organization, "dates": dates, "header": "", "lines": []}
            if location:
                active["location"] = location
            entries.append(active)
        elif line and (active is None or ("|" in line and not BULLET.match(line) and not RESPONSIBILITY.search(line))):
            is_header = "|" in line and not BULLET.match(line) and not RESPONSIBILITY.search(line)
            active = {"title": "", "organization": "", "dates": "", "header": line if is_header else "",
                      "lines": [] if is_header else [lines[index]]}
            entries.append(active)
        elif active is not None:
            active["lines"].append(lines[index])
        index += consumed
    return entries if any(entry["title"] or entry["organization"] for entry in entries) else []


def skill_items(line):
    items, start, depth = [], 0, 0
    for index, char in enumerate(line):
        if char == "(":
            depth += 1
        elif char == ")" and depth:
            depth -= 1
        elif depth == 0 and SKILL_SEPARATOR.fullmatch(char):
            items.append(line[start:index].strip())
            start = index + 1
    items.append(line[start:].strip())
    return [item for item in items if item]


def structured_skills(lines):
    groups, remaining = [], []
    has_group = any(SKILL_GROUP.fullmatch(BULLET.sub("", line.strip(), count=1)) for line in lines)
    for index, original in enumerate(lines):
        line = BULLET.sub("", original.strip(), count=1)
        group = SKILL_GROUP.fullmatch(line)
        items = skill_items(group["items"] if group else line)
        if (not group and not BULLET.match(original) and len(items) == 1 and line[:1].isupper()
                and len(line.split()) <= 8 and index + 1 < len(lines) and BULLET.match(lines[index + 1])):
            groups.append({"label": line, "items": []})
        elif not items or any(len(item.split()) > 6 or SKILL_PROSE.search(item) for item in items):
            if original.strip():
                remaining.append(original)
        elif group:
            groups.append({"label": group["label"], "items": items})
        elif BULLET.match(original) and groups and groups[-1]["label"]:
            groups[-1]["items"].extend(items)
        elif has_group and len(items) == 1:
            remaining.append(original)
        elif groups and not groups[-1]["label"]:
            groups[-1]["items"].extend(items)
        else:
            groups.append({"label": "", "items": items})
    return groups, remaining


def project_blocks(lines):
    projects, remaining = [], []
    for block in "\n".join(lines).strip().split("\n\n"):
        rows = block.splitlines()
        if not rows:
            continue
        title, *body = rows
        if (body and len(title.split()) <= 12 and not BULLET.match(title)
                and not title.endswith((".", "!", "?")) and not RESPONSIBILITY.search(title)):
            text = re.sub(r"(?<=\w)-\n(?=\w)", "-", "\n".join(body))
            projects.append({"title": title, "text": " ".join(text.splitlines())})
        else:
            remaining.extend(block.splitlines())
    return projects, remaining


def contact_fields(lines):
    if not lines:
        return []
    return [part.strip() for part in re.split(r" {2,}|\t+", lines[0], maxsplit=1)]


def contact_label(line):
    value = line.casefold()
    if "@" in value and "://" not in value:
        return "Email"
    if re.fullmatch(r"[+()0-9. -]+", value) and sum(char.isdigit() for char in value) >= 7:
        return "Phone"
    if "linkedin.com/" in value:
        return "LinkedIn"
    if "github.com/" in value:
        return "GitHub"
    if value.startswith(("https://", "http://", "www.")):
        return "Website"
    return "Location" if "," in line and len(line.split()) <= 10 else "Details"


def structure_section(section):
    """Return view data for canonical section dictionaries without mutating them.

    A view has kind, entries, groups, and lines. Each entry has title,
    organization, dates, header, and lines. Header holds ambiguous composite
    headings verbatim. Groups have a label (possibly empty) and skill items.
    Detail and fallback lines keep source wording and list markers.
    """
    kind = section_kind(section["title"])
    lines = section["text"].splitlines()
    display = {"kind": "text", "entries": [], "groups": [], "lines": lines}
    if section["title"] == "Resume details" and lines and len(lines[0].split()) <= 12 and any(
        "@" in line or "http" in line for line in lines[1:]):
        identity = contact_fields(lines)
        start = 1
        if (len(identity) == 1 and len(lines) > 1 and len(lines[1].split()) <= 12
                and contact_label(lines[1]) == "Details" and has_name_marker(ROLE, lines[1])):
            identity.append(lines[1])
            start = 2
        contacts = [(contact_label(line), line) for line in lines[start:] if line.strip()]
        display.update(kind="contact", identity=identity, contacts=contacts, lines=[])
    elif kind == "summary":
        display["kind"] = kind
    elif kind == "projects" and any(lines):
        projects, remaining = project_blocks(lines)
        if projects:
            display.update(kind="projects", projects=projects, lines=remaining)
    elif kind == "experience":
        entries = structured_entries(lines, ROLE, EMPLOYER)
        if entries:
            display.update(kind="experience", entries=entries, lines=[])
    elif kind == "education":
        entries = structured_entries(lines, QUALIFICATION, INSTITUTION)
        if entries:
            display.update(kind="education", entries=entries, lines=[])
    elif kind == "skills":
        groups, remaining = structured_skills(lines)
        if groups:
            display.update(kind="skills", groups=groups, lines=remaining)
    return display
