import pytest

from components.data_path import DATA_STACK_DEPTH, RETURN_STACK_DEPTH, DataPath
from isa import WORD_MASK, Opcode, encode
from machine import simulation
from memory.ram import RAM_LATENCY
from microcode.microcode import AluOp


def stack_program(*ops: tuple[Opcode, int]) -> list[int]:
    return [*(encode(op, operand) for op, operand in ops), encode(Opcode.HALT)]


def test_register_stack_operations_do_not_use_memory(monkeypatch: pytest.MonkeyPatch) -> None:
    def unexpected_alu(_datapath: DataPath, op: AluOp) -> None:
        pytest.fail(f"unexpected ALU operation: {op}")

    monkeypatch.setattr(DataPath, "alu_result", unexpected_alu)
    image = stack_program(
        (Opcode.PUSH, 1),
        (Opcode.PUSH, 2),
        (Opcode.SWAP, 0),
        (Opcode.OVER, 0),
        (Opcode.TOR, 0),
        (Opcode.RFETCH, 0),
        (Opcode.FROMR, 0),
        (Opcode.DROP, 0),
    )
    _, cpu, memory = simulation(image, "", 100)
    dp = cpu.data_path
    assert cpu.halted
    assert dp.data_stack.words[: dp.data_stack.depth] == [2, 1, 2]
    assert dp.return_stack.depth == 0
    assert memory.ram.words[: len(image)] == image
    assert (memory.cache.hits, memory.cache.misses) == (6, 3)
    assert cpu.ticks == 2 * len(image) + 3 * (RAM_LATENCY - 1)


def test_fetch_increments_pc_and_dispatches_only_when_ready() -> None:
    image = stack_program((Opcode.PUSH, 7))
    _, cpu, _ = simulation(image, "", RAM_LATENCY - 1)
    dp = cpu.data_path
    assert (dp.program_counter, dp.instruction_register, cpu.mir.label) == (0, 0, "fetch0")
    cpu.tick()
    assert (dp.program_counter, dp.instruction_register, cpu.mir.label) == (4, image[0], "push0")
    cpu.tick()
    assert dp.data_stack.peek() == 7


def test_store_preserves_operands_until_ram_is_ready() -> None:
    address = 0x100
    image = stack_program((Opcode.PUSH, 42), (Opcode.PUSH, address), (Opcode.STORE, 0))
    _, cpu, memory = simulation(image, "", RAM_LATENCY + 4)
    assert cpu.mir.label == "store0"
    dp = cpu.data_path
    for _ in range(RAM_LATENCY - 1):
        cpu.tick()
        assert dp.data_stack.depth == 2
        assert memory.ram.words[address // 4] == 0
    cpu.tick()
    assert dp.data_stack.depth == 0
    assert memory.ram.words[address // 4] == 42


def test_call_exec_and_ret_use_old_pc_and_stack_top() -> None:
    image = [
        encode(Opcode.CALL, 16),
        encode(Opcode.PUSH, 16),
        encode(Opcode.EXEC),
        encode(Opcode.HALT),
        encode(Opcode.RFETCH),
        encode(Opcode.RET),
    ]
    _, cpu, _ = simulation(image, "", 100)
    dp = cpu.data_path
    assert cpu.halted
    assert dp.data_stack.words[: dp.data_stack.depth] == [4, 12]
    assert dp.return_stack.depth == 0


@pytest.mark.parametrize(
    ("opcode", "a", "b", "expected"),
    [
        (Opcode.LT, -(2**31), 1, WORD_MASK),
        (Opcode.GT, 2**31 - 1, -1, WORD_MASK),
        (Opcode.GT, 5, 5, 0),
        (Opcode.ULT, -1, 1, 0),
        (Opcode.EQ, -1, -1, WORD_MASK),
    ],
)
def test_comparison_flags(opcode: Opcode, a: int, b: int, expected: int) -> None:
    image = [
        encode(Opcode.PUSH, 24),
        encode(Opcode.LOAD),
        encode(Opcode.PUSH, 28),
        encode(Opcode.LOAD),
        encode(opcode),
        encode(Opcode.HALT),
        a & WORD_MASK,
        b & WORD_MASK,
    ]
    _, cpu, _ = simulation(image, "", 100)
    assert cpu.data_path.data_stack.depth == 1
    assert cpu.data_path.data_stack.peek() == expected


@pytest.mark.parametrize("opcode", [Opcode.DROP, Opcode.DUP, Opcode.SWAP, Opcode.LOAD])
def test_empty_data_stack(opcode: Opcode) -> None:
    with pytest.raises(ValueError, match="data stack underflow"):
        simulation([encode(opcode)], "", 100)


def test_bad_store_cannot_write_to_memory() -> None:
    image = stack_program((Opcode.PUSH, 0), (Opcode.STORE, 0))
    _, cpu, memory = simulation(image, "", RAM_LATENCY + 2)
    with pytest.raises(ValueError, match="data stack underflow"):
        cpu.tick()
    assert memory.ram.words[: len(image)] == image


def test_stack_bounds() -> None:
    image = [encode(Opcode.PUSH, 1)] * DATA_STACK_DEPTH + [
        encode(Opcode.SWAP),
        encode(Opcode.HALT),
    ]
    _, cpu, _ = simulation(image, "", 10_000)
    assert cpu.halted
    assert cpu.data_path.data_stack.depth == DATA_STACK_DEPTH
    with pytest.raises(ValueError, match="data stack overflow"):
        simulation([encode(Opcode.PUSH)] * (DATA_STACK_DEPTH + 1), "", 10_000)
    with pytest.raises(ValueError, match="return stack overflow"):
        simulation([encode(Opcode.CALL)], "", 2 * RETURN_STACK_DEPTH + 20)
    with pytest.raises(ValueError, match="return stack underflow"):
        simulation([encode(Opcode.RET)], "", 100)
