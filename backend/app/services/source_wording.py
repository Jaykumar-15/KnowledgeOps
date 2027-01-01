"""The sources' wording for questions that use other words (T-083, DESIGN §4).

Students ask how to "enroll in a course"; the articles say "add a course" to a
schedule, so the search scored them under the relevance threshold. When a question
matches a rule here, the service also searches for the rule's fixed phrase. The
phrase never contains text from the question, and there is no Gemini chat call.

Keep the list short: add a rule only for a measured miss, with a question in the
evaluation set (D-050).
"""

from __future__ import annotations

import re

ADD_COURSE_PHRASE = "How do I add a course to my schedule?"

_COURSE = r"(?:course|class)(?:es|s)?\b"
# "enroll in a course", "register for my next classes", "sign up for a class"; also
# "course registration". Not "enrolled" (a status) and not "full course load".
_ENROLL_IN_COURSE = re.compile(
    r"\b(?:enroll?|enroll?ing|register|registering|sign(?:ing)?\s+up)\s+"
    r"(?:in|into|for|to)\s+(?:[\w'’-]+\s+){0,3}?" + _COURSE + r"(?!\s+load)"
    r"|\b(?:course|class)\s+(?:registration|enroll?ment)\b",
    re.IGNORECASE,
)
# Other topics with their own articles: admission to a programme, internship (CPT)
# courses, proof of enrollment, and other schools.
_OTHER_TOPIC = re.compile(
    r"\b(?:program(?:me)?s?|degrees?|certificates?|bootcamps?|admissions?"
    r"|internships?|cpt|opt|proof|prove|verif\w*|letters?"
    r"|(?:an)?other\s+(?:school|college|university|institution))\b",
    re.IGNORECASE,
)


def source_wording(question: str) -> str | None:
    """The fixed phrase to search for as well, or None when no rule matches."""
    if _ENROLL_IN_COURSE.search(question) and not _OTHER_TOPIC.search(question):
        return ADD_COURSE_PHRASE
    return None
