"""Step-by-step analytical solution builder and report formatter (Module G, Bonus +20%)."""

from __future__ import annotations

from src.models import CalculationReport, StepRecord


class StepBuilder:
    """Fluent helper for constructing sequential LaTeX calculation steps."""

    def __init__(
        self,
        module_name: str,
        method_name: str,
        inputs_summary: dict[str, str],
    ) -> None:
        self._module_name = module_name
        self._method_name = method_name
        self._inputs_summary = dict(inputs_summary)
        self._steps: list[StepRecord] = []
        self._final_results: dict[str, str] = {}
        self._assumptions: list[str] = []
        self._warnings: list[str] = []
        self._references: list[str] = []

    def add_step(
        self,
        title: str,
        formula_latex: str,
        substitution_latex: str,
        result_text: str,
        explanation: str = "",
    ) -> None:
        """Append a numbered calculation step with LaTeX formula and numerical substitution."""
        step_num = len(self._steps) + 1
        self._steps.append(
            StepRecord(
                step_number=step_num,
                title=title,
                formula_latex=formula_latex,
                substitution_latex=substitution_latex,
                result_text=result_text,
                explanation=explanation,
            )
        )

    def add_result(self, key: str, value: str) -> None:
        """Record a key final output entry."""
        self._final_results[key] = value

    def add_assumption(self, text: str) -> None:
        """Record an engineering modeling assumption (Note 9)."""
        if text not in self._assumptions:
            self._assumptions.append(text)

    def add_warning(self, text: str) -> None:
        """Record a domain boundary or engineering caution warning."""
        if text not in self._warnings:
            self._warnings.append(text)

    def add_warnings(self, warnings: list[str]) -> None:
        """Record multiple warning messages without duplicates."""
        for w in warnings:
            self.add_warning(w)

    def add_reference(self, ref: str) -> None:
        """Record a Braja Das 7th Ed. SI section/equation/figure citation."""
        if ref not in self._references:
            self._references.append(ref)

    def build(self) -> CalculationReport:
        """Finalize and return the structured CalculationReport."""
        return CalculationReport(
            module_name=self._module_name,
            method_name=self._method_name,
            inputs_summary=self._inputs_summary,
            steps=list(self._steps),
            final_results=dict(self._final_results),
            assumptions=list(self._assumptions),
            warnings=list(self._warnings),
            references=list(self._references),
        )


def format_report_markdown(report: CalculationReport) -> str:
    """Render a CalculationReport as a standalone Markdown + LaTeX document."""
    lines: list[str] = [
        f"# {report.module_name}",
        f"**Method:** {report.method_name}",
        "",
        "## 1. Input Summary (SI Units)",
    ]
    for k, v in report.inputs_summary.items():
        lines.append(f"- **{k}:** {v}")

    if report.warnings:
        lines.extend(["", "## 2. Engineering Warnings & Bounds Checks"])
        for w in report.warnings:
            lines.append(f"- **WARNING:** {w}")

    lines.extend(["", "## 3. Step-by-Step Analytical Solution"])
    for step in report.steps:
        lines.append(f"### Step {step.step_number}: {step.title}")
        if step.explanation:
            lines.append(step.explanation)
        if step.formula_latex:
            lines.append(f"$$\n{step.formula_latex}\n$$")
        if step.substitution_latex:
            lines.append(f"$$\n{step.substitution_latex}\n$$")
        lines.append(f"**Result:** {step.result_text}")
        lines.append("")

    lines.extend(["## 4. Final Summary Results"])
    for k, v in report.final_results.items():
        lines.append(f"- **{k}:** {v}")

    if report.assumptions:
        lines.extend(["", "## 5. Assumptions & Modeling Notes"])
        for a in report.assumptions:
            lines.append(f"- {a}")

    if report.references:
        lines.extend(["", "## 6. Authoritative References"])
        for r in report.references:
            lines.append(f"- {r}")

    lines.append("")
    return "\n".join(lines)
