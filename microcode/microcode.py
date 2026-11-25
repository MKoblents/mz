import csv
from dataclasses import dataclass
from enum import IntEnum, auto
from pathlib import Path

NEXT = 0x1FF


class StackOp(IntEnum):
    HOLD = 0
    PUSH = auto()
    POP = auto()
    REPLACE = auto()
    REDUCE = auto()
    SWAP = auto()
    DROP_TWO = auto()


class Source(IntEnum):
    ALU = 0
    IMM = auto()
    T = auto()
    S = auto()
    R = auto()
    MEM = auto()
    BOOL = auto()


class ReturnOp(IntEnum):
    HOLD = 0
    PUSH_PC = auto()
    PUSH_T = auto()
    POP = auto()


class PcOp(IntEnum):
    HOLD = 0
    INC = auto()
    IMM = auto()
    T = auto()
    R = auto()
    IMM_IF = auto()


class AluOp(IntEnum):
    NONE = 0
    ADD = auto()
    SUB = auto()
    MUL = auto()
    DIV = auto()
    MOD = auto()
    AND = auto()
    OR = auto()
    XOR = auto()
    SHL = auto()
    SHR = auto()
    PASS_T = auto()


class MemOp(IntEnum):
    NONE = 0
    FETCH = auto()
    LOAD = auto()
    STORE = auto()


class Test(IntEnum):
    ALWAYS = 0
    Z = auto()
    NZ = auto()
    C = auto()
    LT = auto()
    GT = auto()


@dataclass(frozen=True)
class Microinstruction:
    label: str
    stack: StackOp = StackOp.HOLD
    source: Source = Source.ALU
    rstack: ReturnOp = ReturnOp.HOLD
    pc: PcOp = PcOp.HOLD
    alu: AluOp = AluOp.NONE
    latch_sr: bool = False
    mem: MemOp = MemOp.NONE
    test: Test = Test.ALWAYS
    halt: bool = False
    addr: int = NEXT


def parse_microinstruction(row: dict[str, str], labels: dict[str, int]) -> Microinstruction:
    return Microinstruction(
        label=row["label"],
        stack=StackOp[row["stack"] or "HOLD"],
        source=Source[row["source"] or "ALU"],
        rstack=ReturnOp[row["rstack"] or "HOLD"],
        pc=PcOp[row["pc"] or "HOLD"],
        alu=AluOp[row["alu"] or "NONE"],
        latch_sr=row["latch_sr"] == "1",
        mem=MemOp[row["mem"] or "NONE"],
        test=Test[row["test"] or "ALWAYS"],
        halt=row["halt"] == "1",
        addr=labels[row["goto"]] if row["goto"] else NEXT,
    )


def load_microcode(path: str) -> tuple[list[Microinstruction], dict[str, int]]:
    with Path(path).open(newline="", encoding="utf-8") as file:
        rows = list(csv.DictReader(file))
    labels = {row["label"]: index for index, row in enumerate(rows)}
    if len(labels) != len(rows):
        raise ValueError("duplicate microinstruction labels")
    if len(rows) > NEXT:
        raise ValueError("microprogram ROM is too large")
    rom = []
    for row in rows:
        try:
            rom.append(parse_microinstruction(row, labels))
        except KeyError as exc:
            raise ValueError(f"bad field in microinstruction {row.get('label')!r}: {exc}") from exc
    return rom, labels


def load_decoder(path: str, labels: dict[str, int]) -> dict[int, int]:
    decoder: dict[int, int] = {}
    with Path(path).open(newline="", encoding="utf-8") as file:
        for row in csv.reader(file):
            if len(row) < 2 or not row[0].strip():
                continue
            label = row[1].strip()
            if label not in labels:
                raise ValueError(f"unknown label {label!r} in decoder")
            decoder[int(row[0], 16)] = labels[label]
    return decoder
