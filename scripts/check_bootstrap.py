from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    metadata = (ROOT / "pyproject.toml").read_text()
    assert 'name = "lumivara"' in metadata
    assert 'requires-python = ">=3.14,<3.15"' in metadata
    assert (ROOT / "lumivara" / "hooks.py").is_file()
    assert (ROOT / "lumivara" / "modules.txt").is_file()

    python_files = list((ROOT / "lumivara").rglob("*.py"))
    assert python_files, "No Python source files found"
    for path in python_files:
        compile(path.read_text(), str(path), "exec")

    print(f"Bootstrap checks: PASS ({len(python_files)} Python files compiled)")


if __name__ == "__main__":
    main()
