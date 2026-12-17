"""Export all project Python source files into a single standalone Notepad file All_Source_Code.txt (Note 14)."""

from __future__ import annotations

from pathlib import Path


INCLUDED_SCRIPTS = {"export_source_txt.py"}


def export_all_source(root: Path | None = None, output_name: str = "All_Source_Code.txt") -> Path:
    """Concatenate all core Python source files in src/, app.py, scripts/, and tests/ with clear headers."""
    project_root = root or Path(__file__).resolve().parent.parent
    out_path = project_root / output_name

    # Collect in deterministic logical order
    candidates: list[Path] = []
    for folder in ("src",):
        candidates.extend(sorted((project_root / folder).glob("*.py")))
    app_file = project_root / "app.py"
    if app_file.exists():
        candidates.append(app_file)
    scripts_dir = project_root / "scripts"
    if scripts_dir.exists():
        candidates.extend(
            p for p in sorted(scripts_dir.glob("*.py")) if p.name in INCLUDED_SCRIPTS
        )
    tests_dir = project_root / "tests"
    if tests_dir.exists():
        candidates.extend(sorted(tests_dir.glob("*.py")))

    blocks: list[str] = [
        "=" * 88,
        "AFE05 ADVANCED FOUNDATION ENGINEERING — PROJECT 1 (STUDENT ID DIGIT = 7)",
        "Shallow Foundation Bearing Capacity & Settlement Analysis — Complete Python Source Code",
        "Reference: Braja M. Das, Principles of Foundation Engineering (SI 7th Ed.)",
        "=" * 88,
        "",
    ]

    for py_path in candidates:
        rel = py_path.relative_to(project_root).as_posix()
        content = py_path.read_text(encoding="utf-8")
        blocks.append("=" * 88)
        blocks.append(f"FILE: {rel}")
        blocks.append("=" * 88)
        blocks.append(content.rstrip())
        blocks.append("")

    out_path.write_text("\n".join(blocks) + "\n", encoding="utf-8")
    return out_path


if __name__ == "__main__":
    generated = export_all_source()
    print(f"Exported standalone source archive to: {generated}")
