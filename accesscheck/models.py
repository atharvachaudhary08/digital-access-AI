from dataclasses import dataclass, field
from enum import StrEnum


class Status(StrEnum):
    PASS = "PASS"
    FAIL = "FAIL"
    VERIFY = "REQUIRES VERIFICATION"
    NA = "NOT APPLICABLE"
    ERROR = "ERROR"


@dataclass
class Finding:
    reason: str
    location: str
    html: str
    context: str
    requires_verification: bool = False
    guideline: str | None = None
    finding_id: str = ""
    tag: str = "document"

    @property
    def status(self) -> Status:
        return Status.VERIFY if self.requires_verification else Status.FAIL


@dataclass
class RuleResult:
    rule_id: str
    name: str
    evaluated_count: int = 0
    findings: list[Finding] = field(default_factory=list)
    error: str | None = None
    excluded_count: int = 0
    notes: list[str] = field(default_factory=list)

    @property
    def status(self) -> Status:
        if self.error:
            return Status.ERROR
        if any(not f.requires_verification for f in self.findings):
            return Status.FAIL
        if self.findings:
            return Status.VERIFY
        return Status.PASS if self.evaluated_count else Status.NA


@dataclass
class Analysis:
    url: str
    results: list[RuleResult]
    element_count: int
    coverage_notes: list[str] = field(default_factory=list)
    evaluated_element_count: int = 0
    document_check_count: int = 2
