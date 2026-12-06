"""Interpret eligible work items from the captured GitHub issue sources."""

import re


class TicketInterpretationError(ValueError):
    """An issue needs clarification or an explicit choice by the developer."""


HEADING = re.compile(r" {0,3}(#{1,6})[ \t]+(.+?)[ \t]*#*[ \t]*$")
FENCE = re.compile(r" {0,3}(`{3,}|~{3,})(.*)")
CHECKBOX = re.compile(r" {0,3}[-+*][ \t]+\[[ xX]\][ \t]+(\S.*)")
LIST_ITEM = re.compile(r"[ \t]*(?:[-+*]|[0-9]+[.)])[ \t]+")
BRIEF_FIELD = re.compile(r"\*\*[^*]+:\*\*(?:[ \t].*)?$")
BRIEF_ACCEPTANCE = re.compile(r"\*\*acceptance criteria:?\*\*:?", re.IGNORECASE)
INLINE_CODE_OR_COMMENT = re.compile(r"(?<!`)(`+)(?!`).*?(?<!`)\1(?!`)|<!--.*?(?:-->|\Z)")
TOP_PARENT = re.compile(r" {0,3}Part of[ \t]+(.+)", re.IGNORECASE)
TOP_BLOCKERS = re.compile(r" {0,3}(?:Blocked by:|\*\*Blocked by:\*\*)[ \t]*(.*)", re.IGNORECASE)
NO_BLOCKERS = re.compile(r"(?:[-+*][ \t]+)?none(?:[ \t]*\(can start immediately\))?\.?", re.IGNORECASE)
REPOSITORY = r"[A-Za-z0-9][A-Za-z0-9-]*/[A-Za-z0-9_.-]+"
REFERENCE = re.compile(
    rf"(?<![\w/#@.:-])(?:https://github\.com/(?P<url_repo>{REPOSITORY})/issues/"
    rf"(?P<url_number>[1-9][0-9]*)/?|(?:(?P<ref_repo>{REPOSITORY}))?#"
    r"(?P<ref_number>[1-9][0-9]*))(?![\w/#?=&-])",
    re.IGNORECASE,
)


def markdown_lines(body):
    """Return top-level Markdown lines, leaving quoted and literal examples out."""
    fence = None
    in_comment = False
    for raw in body.splitlines():
        if fence:
            close = FENCE.fullmatch(raw)
            if close and close[1][0] == fence[0] and len(close[1]) >= len(fence) and not close[2].strip():
                fence = None
            yield ""
            continue
        if not in_comment and raw.lstrip().startswith(">"):
            yield ""
            continue
        line = raw
        if in_comment:
            end = line.find("-->")
            if end == -1:
                yield ""
                continue
            line = line[end + 3:]
            in_comment = False
        opener = FENCE.fullmatch(line)
        if opener:
            fence = opener[1]
            yield ""
            continue
        def keep_code(token):
            nonlocal in_comment
            if token[1]:
                return token[0]
            in_comment = not token[0].endswith("-->")
            return ""

        yield INLINE_CODE_OR_COMMENT.sub(keep_code, line)


def heading(line):
    match = HEADING.fullmatch(line)
    if match:
        return len(match[1]), match[2].strip().removesuffix(":").casefold()
    return None


def sections(lines, name):
    for index, line in enumerate(lines):
        current = heading(line)
        if current is None or current[1] != name:
            continue
        end = next(
            (i for i in range(index + 1, len(lines))
             if (following := heading(lines[i])) and following[0] <= current[0]),
            len(lines),
        )
        yield lines[index + 1:end]


def checklist(lines):
    criteria = []
    current = None
    for line in lines:
        match = CHECKBOX.fullmatch(line)
        if match:
            current = [match[1].strip()]
            criteria.append(current)
        elif not line.strip() or heading(line) or LIST_ITEM.match(line) or BRIEF_FIELD.fullmatch(line.strip()):
            current = None
        elif current is not None:
            current.append(line.strip())
    return [" ".join(parts) for parts in criteria]


def criteria_for(body, *, from_brief):
    lines = list(markdown_lines(body))
    if from_brief:
        lines = [line for section in sections(lines, "agent brief") for line in section]
        # The pinned triage template labels its fields with bold text.
        lines = ["## Acceptance criteria" if BRIEF_ACCEPTANCE.fullmatch(line.strip())
                 else "## Brief field" if BRIEF_FIELD.fullmatch(line.strip()) else line for line in lines]
    criteria_sections = list(sections(lines, "acceptance criteria"))
    if criteria_sections or from_brief:
        return [criterion for section in criteria_sections for criterion in checklist(section)]
    return checklist(lines)


def issue_references(text, issue, field):
    expected = issue["url"].casefold().rsplit("/issues/", 1)[0].removeprefix("https://github.com/")
    numbers = set()
    for match in REFERENCE.finditer(text):
        repository = match["url_repo"] or match["ref_repo"]
        number = int(match["url_number"] or match["ref_number"])
        if repository and repository.casefold() != expected:
            raise TicketInterpretationError(
                f"{issue['url']} declares a cross-repository {field}: {match[0]}."
            )
        numbers.add(number)
    return numbers


def text_relationship(issue, *, parent=False):
    lines = list(markdown_lines(issue["body"]))
    pattern = TOP_PARENT if parent else TOP_BLOCKERS
    # The tracker fallback is a header line above the first Markdown heading.
    header_end = next((i for i, line in enumerate(lines) if heading(line)), len(lines))
    declarations = [
        [match[1]] if parent else match[1].split(",")
        for line in lines[:header_end] if (match := pattern.fullmatch(line))
    ]
    names = ("parent", "parent (optional)") if parent else ("blocked by",)
    declarations.extend(
        [" ".join(section).strip()] if parent else [line.strip() for line in section if line.strip()]
        for name in names for section in sections(lines, name)
    )
    if not declarations:
        return None

    field = "parent" if parent else "blocker"
    parsed = []
    for entries in declarations:
        if not parent and len(entries) == 1 and NO_BLOCKERS.fullmatch(entries[0].strip()):
            parsed.append(set())
            continue
        numbers = set()
        for entry in entries or ("",):
            references = issue_references(entry, issue, field)
            if len(references) != 1:
                raise TicketInterpretationError(
                    f"{issue['url']} needs a clear GitHub issue reference in its {field} declaration."
                )
            numbers.update(references)
        parsed.append(numbers)
    if any(numbers != parsed[0] for numbers in parsed[1:]):
        raise TicketInterpretationError(f"{issue['url']} has conflicting text {field} declarations.")
    return parsed[0]


def text_blockers(issue):
    """Return same-repository blocker numbers for the stable source capture."""
    return sorted(text_relationship(issue) or ())


def membership(ticket, spec, native_children):
    if spec is None:
        return None
    parent = text_relationship(ticket, parent=True)
    native = native_children is not None and any(
        child["id"] == ticket["id"] and child["number"] == ticket["number"] for child in native_children
    )
    if native and parent is not None and parent != {spec["number"]}:
        raise TicketInterpretationError(
            f"{ticket['url']} has conflicting native and text parent declarations for {spec['url']}."
        )
    if native or parent == {spec["number"]}:
        return {"source": "native" if native else "text", "url": spec["url"]}
    raise TicketInterpretationError(f"{ticket['url']} is not a child of {spec['url']}.")


def blockers(ticket, native_blockers):
    text = text_relationship(ticket)
    if native_blockers is None:
        return sorted(text or ())
    numbers = {blocker["number"] for blocker in native_blockers[ticket["number"]]}
    if text is not None and text != numbers:
        raise TicketInterpretationError(
            f"{ticket['url']} has conflicting native and text blocker declarations. "
            "Resolve them or select text-backed mode for a tracker using text relationships."
        )
    return sorted(numbers)


def acceptance(ticket, brief_urls, prose):
    briefs = [comment for comment in ticket["comments"]
              if any(current[1] == "agent brief"
                     for line in markdown_lines(comment["body"]) if (current := heading(line)))]
    selected = [comment for comment in briefs if comment["url"] in brief_urls]
    if len(selected) > 1:
        raise TicketInterpretationError(f"Select only one Agent Brief URL for {ticket['url']}.")
    if not selected and briefs:
        if len(briefs) != 1 or briefs[0]["author_association"] != "OWNER" or not briefs[0]["author"]:
            urls = ", ".join(comment["url"] for comment in briefs)
            raise TicketInterpretationError(
                f"Ambiguous Agent Brief for {ticket['url']}. Select the exact comment URL: {urls}."
            )
        selected = briefs

    source = selected[0] if selected else ticket
    criteria = criteria_for(source["body"], from_brief=bool(selected))
    source_type = "brief" if selected else "issue"
    if prose:
        if criteria:
            raise TicketInterpretationError(
                f"{source['url']} already has an acceptance checklist. Use its captured criteria."
            )
        if any(not statement.strip() or statement not in source["body"] for statement in prose):
            raise TicketInterpretationError(
                f"The selected acceptance statements must be verbatim text from {source['url']}."
            )
        criteria = list(prose)
        source_type = "prose"
    if not criteria:
        raise TicketInterpretationError(
            f"Missing acceptance criteria in {source['url']}. "
            f"Clarify the issue or supply verbatim text with --criterion {ticket['number']}:TEXT."
        )
    return {"source": source_type, "url": source["url"], "body": source["body"], "criteria": criteria}


def interpret(capture, *, ready_label="ready-for-agent", brief_urls=(), prose=None):
    """Keep the source evidence beside each ticket's interpreted controls."""
    prose = {} if prose is None else prose
    tickets = capture["tickets"]
    unknown_numbers = prose.keys() - {ticket["number"] for ticket in tickets}
    if unknown_numbers:
        raise TicketInterpretationError(f"Acceptance statements name unselected issue #{min(unknown_numbers)}.")
    brief_urls = set(brief_urls)
    interpreted = []
    for ticket in tickets:
        if ticket["state"] != "open" or ready_label not in ticket["labels"]:
            raise TicketInterpretationError(
                f"{ticket['url']} must be open and labeled {ready_label!r}."
            )
        spec_membership = membership(ticket, capture["spec"], capture["native_children"])
        blocker_numbers = blockers(ticket, capture["native_blockers"])
        criteria = acceptance(ticket, brief_urls, prose.get(ticket["number"]))
        brief_urls.discard(criteria["url"])
        interpreted.append({
            **ticket,
            "membership": spec_membership,
            "blocker_numbers": blocker_numbers,
            "acceptance": criteria,
        })
    if brief_urls:
        raise TicketInterpretationError(
            f"No selected ticket has an Agent Brief at {min(brief_urls)}."
        )
    return {**capture, "tickets": interpreted}
