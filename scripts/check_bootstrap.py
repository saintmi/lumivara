import ast
import tomllib

from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    metadata = tomllib.loads((ROOT / "pyproject.toml").read_text())
    assert metadata["project"]["name"] == "lumivara"
    assert metadata["project"]["requires-python"] == ">=3.14,<3.15"
    assert (ROOT / "lumivara" / "hooks.py").is_file()
    assert (ROOT / "lumivara" / "modules.txt").is_file()

    python_files = list((ROOT / "lumivara").rglob("*.py"))
    assert python_files, "No Python source files found"
    for path in python_files:
        ast.parse(path.read_text(), filename=str(path))

    print(f"Bootstrap checks: PASS ({len(python_files)} Python files parsed)")


if __name__ == "__main__":
    main()
