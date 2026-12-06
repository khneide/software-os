import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills/software-os/scripts"))

from afk_github_tickets import TicketInterpretationError, interpret, text_blockers


REPO = "https://github.com/acme/equipment"


def issue(number=57, body="- [ ] Check the result.", **fields):
    return {
        "id": 1000 + number,
        "number": number,
        "url": f"{REPO}/issues/{number}",
        "body": body,
        "state": "open",
        "labels": ["ready-for-agent"],
        "comments": [],
        **fields,
    }


def comment(ticket, ident, body, *, association="OWNER"):
    return {
        "url": f"{ticket['url']}#issuecomment-{ident}",
        "body": body,
        "author": {"id": ident, "login": f"maintainer{ident}"},
        "author_association": association,
    }


def captured(ticket, *, spec=None, children=None, native_blockers=None):
    return {
        "tickets": [ticket],
        "spec": spec,
        "native_children": children,
        "native_blockers": None if native_blockers is None else {ticket["number"]: native_blockers},
    }


class GitHubTicketsTest(unittest.TestCase):
    def test_matt_published_ticket_membership_and_multiline_criterion(self):
        ticket = issue(43, """## Parent
Equipment feature [#42](https://github.com/acme/equipment/issues/42)

## What to build
Record a useful count.

## Acceptance criteria
- [ ] Print the total count
  followed by a newline.
- [x] Leave the old command usable.

## Blocked by
- None (can start immediately).
""")
        work = interpret(captured(ticket, spec=issue(42), children=[], native_blockers=[]))["tickets"][0]
        self.assertEqual(work["membership"], {"source": "text", "url": f"{REPO}/issues/42"})
        self.assertEqual(work["blocker_numbers"], [])
        self.assertEqual(work["acceptance"]["criteria"], [
            "Print the total count followed by a newline.", "Leave the old command usable.",
        ])
        self.assertEqual(work["acceptance"]["body"], ticket["body"])

    def test_native_membership_and_mapped_ready_label(self):
        ticket = issue(labels=["queued"])
        with self.assertRaisesRegex(TicketInterpretationError, "ready-for-agent"):
            interpret(captured(ticket))
        source = captured(ticket, spec=issue(42), children=[ticket], native_blockers=[])
        self.assertEqual(interpret(source, ready_label="queued")["tickets"][0]["membership"]["source"], "native")
        source["native_children"] = []
        with self.assertRaisesRegex(TicketInterpretationError, "child of"):
            interpret(source, ready_label="queued")

    def test_prose_requires_an_exact_explicit_selection(self):
        ticket = issue(body="Print a count.\nLeave the existing commands intact.")
        source = captured(ticket, native_blockers=[])
        with self.assertRaisesRegex(TicketInterpretationError, "Missing acceptance criteria.*issues/57"):
            interpret(source)
        with self.assertRaisesRegex(TicketInterpretationError, "verbatim text"):
            interpret(source, prose={57: ["Print the count."]})
        work = interpret(source, prose={57: ["Leave the existing commands intact.", "Print a count."]})["tickets"][0]
        self.assertIsNone(work["membership"])
        self.assertEqual(work["acceptance"], {
            "source": "prose",
            "url": ticket["url"],
            "body": ticket["body"],
            "criteria": ["Leave the existing commands intact.", "Print a count."],
        })

    def test_authoritative_brief_and_explicit_selection(self):
        ticket = issue()
        body = """## Agent Brief

**Acceptance criteria:**
- [ ] Print the requested count.
  Preserve existing output.

**Out of scope:**
- [ ] Change the tracking service.
"""
        owner = comment(ticket, 3, body)
        member = comment(ticket, 4, body.replace("requested count", "requested summary"), association="MEMBER")
        ticket["comments"] = [owner]
        source = captured(ticket)
        work = interpret(source)["tickets"][0]
        self.assertEqual(work["acceptance"]["criteria"], ["Print the requested count. Preserve existing output."])
        self.assertEqual(work["acceptance"]["url"], owner["url"])
        self.assertEqual(work["acceptance"]["body"], body)

        for briefs in ([owner, member], [member]):
            with self.subTest(briefs=briefs):
                ticket["comments"] = briefs
                with self.assertRaisesRegex(TicketInterpretationError, "Ambiguous Agent Brief.*issuecomment-4"):
                    interpret(source)
                selected = interpret(source, brief_urls=[member["url"]])["tickets"][0]
                self.assertEqual(selected["acceptance"]["url"], member["url"])
                self.assertEqual(selected["acceptance"]["criteria"], [
                    "Print the requested summary. Preserve existing output.",
                ])

    def test_blockers_use_only_explicit_ticket_body_declarations(self):
        ticket = issue(body="""Part of #42
Blocked by: #43, #44

## Acceptance criteria
- [ ] Print a count.

> ## Blocked by
> #99

```markdown
## Blocked by
#98
```
""")
        ticket["comments"] = [
            comment(ticket, 3, "> ## Agent Brief\n> ## Blocked by\n> #99"),
            comment(ticket, 4, "## Blocked by\n- #98"),
        ]
        self.assertEqual(text_blockers(ticket), [43, 44])
        work = interpret(captured(ticket, spec=issue(42)))["tickets"][0]
        self.assertEqual(work["blocker_numbers"], [43, 44])
        self.assertEqual(work["acceptance"]["source"], "issue")
        with self.assertRaisesRegex(TicketInterpretationError, "conflicting native and text blocker"):
            interpret(captured(ticket, spec=issue(42), native_blockers=[issue(43)]))

    def test_incomplete_or_cross_repository_declarations_fail(self):
        cases = {
            "Blocked by: #43, unknown prerequisite": "needs a clear GitHub issue reference",
            "## Blocked by\n- #43\n- unknown prerequisite": "needs a clear GitHub issue reference",
            "## Blocked by\n- https://github.com/acme/other/issues/43": "cross-repository blocker",
            "Blocked by: #43\n\n## Blocked by\n- #44": "conflicting text blocker declarations",
        }
        for body, message in cases.items():
            with self.subTest(body=body), self.assertRaisesRegex(TicketInterpretationError, message):
                text_blockers(issue(body=body))


if __name__ == "__main__":
    unittest.main()
