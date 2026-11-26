import csv
from dataclasses import dataclass
from enum import IntEnum, auto
from pathlib import Path

NEXT = 0x1FF
MICROINSTRUCTION_WIDTH = 31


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


def parse_microinstruction(label: str, bits: str) -> Microinstruction:
    if len(bits) != MICROINSTRUCTION_WIDTH or set(bits) - {"0", "1"}:
        raise ValueError(f"microinstruction {label!r}: expected {MICROINSTRUCTION_WIDTH} bits")

    try:
        return Microinstruction(
            label=label,
            stack=StackOp(int(bits[0:3], 2)),
            source=Source(int(bits[3:6], 2)),
            rstack=ReturnOp(int(bits[6:8], 2)),
            pc=PcOp(int(bits[8:11], 2)),
            alu=AluOp(int(bits[11:15], 2)),
            latch_sr=bits[15] == "1",
            mem=MemOp(int(bits[16:18], 2)),
            test=Test(int(bits[18:21], 2)),
            halt=bits[21] == "1",
            addr=int(bits[22:31], 2),
        )
    except ValueError as exc:
        raise ValueError(f"bad field in microinstruction {label!r}: {exc}") from exc


def load_microcode(path: str) -> tuple[list[Microinstruction], dict[str, int]]:
    rom: list[Microinstruction] = []
    labels: dict[str, int] = {}
    with Path(path).open(newline="", encoding="utf-8") as file:
        reader = csv.DictReader(file)
        if reader.fieldnames != ["label", "bits"]:
            raise ValueError("microcode CSV must have columns label,bits")
        for row in reader:
            label = row["label"]
            bits = row["bits"]
            if not label or bits is None or len(row) != 2:
                raise ValueError(f"bad microinstruction row at line {reader.line_num}")
            if label in labels:
                raise ValueError(f"duplicate microinstruction label {label!r}")
            labels[label] = len(rom)
            rom.append(parse_microinstruction(label, bits))
    if not rom:
        raise ValueError("microprogram ROM is empty")
    if len(rom) > NEXT:
        raise ValueError("microprogram ROM is too large")
    for micro in rom:
        if micro.addr != NEXT and micro.addr >= len(rom):
            raise ValueError(f"microinstruction {micro.label!r}: address {micro.addr} outside ROM")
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
