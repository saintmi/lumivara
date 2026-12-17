import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    metadata = (ROOT / "pyproject.toml").read_text()
    assert 'name = "lumivara"' in metadata
    assert 'requires-python = ">=3.14,<3.15"' in metadata
    assert (ROOT / "lumivara" / "hooks.py").is_file()

    modules_file = ROOT / "lumivara" / "modules.txt"
    assert modules_file.is_file()
    modules = [line.strip() for line in modules_file.read_text().splitlines() if line.strip()]
    assert modules, "No Frappe modules declared"
    for module_name in modules:
        package_name = re.sub(r"[^a-z0-9]+", "_", module_name.lower()).strip("_")
        package_init = ROOT / "lumivara" / package_name / "__init__.py"
        assert package_init.is_file(), f"Missing Python package for Frappe module: {module_name}"

    python_files = list((ROOT / "lumivara").rglob("*.py"))
    assert python_files, "No Python source files found"
    for path in python_files:
        compile(path.read_text(), str(path), "exec")

    json_files = list((ROOT / "lumivara").rglob("*.json"))
    for path in json_files:
        json.loads(path.read_text())

    print(
        "Bootstrap checks: PASS "
        f"({len(python_files)} Python files compiled, "
        f"{len(modules)} modules resolved, {len(json_files)} JSON files parsed)"
    )


if __name__ == "__main__":
    main()
