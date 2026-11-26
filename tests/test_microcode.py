import csv
from pathlib import Path

import pytest

from machine import MICROCODE_PATH
from microcode.microcode import NEXT, Microinstruction, load_microcode, parse_microinstruction


def test_binary_rom_matches_symbolic_table() -> None:
    path = Path(MICROCODE_PATH)
    rom, labels = load_microcode(str(path))
    with path.with_name("microcode_symbolic.csv").open(newline="", encoding="utf-8") as file:
        rows = list(csv.DictReader(file))

    assert [micro.label for micro in rom] == [row["label"] for row in rows]
    for index, (micro, row) in enumerate(zip(rom, rows, strict=True)):
        defaults = Microinstruction(label=micro.label)
        assert labels[micro.label] == index
        for field in ("stack", "source", "rstack", "pc", "alu", "mem", "test"):
            assert getattr(micro, field).name == (row[field] or getattr(defaults, field).name)
        assert micro.latch_sr == (row["latch_sr"] == "1")
        assert micro.halt == (row["halt"] == "1")
        assert micro.addr == (labels[row["goto"]] if row["goto"] else NEXT)


@pytest.mark.parametrize(
    ("bits", "message"),
    [
        ("0" * 30, "expected 31 bits"),
        ("0" * 30 + "2", "expected 31 bits"),
        ("111" + "0" * 28, "bad field"),
    ],
)
def test_rejects_invalid_binary_word(bits: str, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        parse_microinstruction("invalid", bits)


def test_load_rejects_jump_outside_rom(tmp_path: Path) -> None:
    path = tmp_path / "microcode.csv"
    path.write_text(f"label,bits\njump,{2:031b}\n", encoding="utf-8")
    with pytest.raises(ValueError, match="address 2 outside ROM"):
        load_microcode(str(path))
