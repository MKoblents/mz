from dataclasses import dataclass

from components.register_stack import RegisterStack
from isa import OPCODE_SHIFT, OPERAND_BITS, SIGN_BIT, WORD_MASK, sign_extend, to_signed, to_unsigned
from microcode.microcode import (
    AluOp,
    MemOp,
    Microinstruction,
    PcOp,
    ReturnOp,
    Source,
    StackOp,
    Test,
)

DATA_STACK_DEPTH = 512
RETURN_STACK_DEPTH = 256

STACK_EFFECT = {
    StackOp.HOLD: (0, 0),
    StackOp.PUSH: (0, 1),
    StackOp.POP: (1, 0),
    StackOp.REPLACE: (1, 1),
    StackOp.REDUCE: (2, 1),
    StackOp.SWAP: (2, 2),
    StackOp.DROP_TWO: (2, 0),
}


@dataclass(frozen=True)
class Flags:
    n: bool = False
    z: bool = False
    v: bool = False
    c: bool = False

    def test(self, condition: Test) -> bool:
        if condition is Test.Z:
            return self.z
        if condition is Test.NZ:
            return not self.z
        if condition is Test.C:
            return self.c
        if condition is Test.LT:
            return self.n != self.v
        if condition is Test.GT:
            return not self.z and self.n == self.v
        return True


class DataPath:
    def __init__(self) -> None:
        self.data_stack = RegisterStack("data", DATA_STACK_DEPTH)
        self.return_stack = RegisterStack("return", RETURN_STACK_DEPTH)
        self.program_counter = 0
        self.instruction_register = 0
        self.status_register = Flags()

    def immediate(self) -> int:
        return sign_extend(self.instruction_register, OPERAND_BITS)

    def memory_operands(self, op: MemOp) -> tuple[int, int]:
        if op is MemOp.FETCH:
            return self.program_counter, 0
        if op is MemOp.LOAD:
            return self.data_stack.peek(), 0
        if op is MemOp.STORE:
            return self.data_stack.peek(), self.data_stack.peek(1)
        return 0, 0

    def next_pc(self, micro: Microinstruction) -> int:
        if micro.pc is PcOp.INC:
            return to_unsigned(self.program_counter + 4)
        if micro.pc is PcOp.IMM or (
            micro.pc is PcOp.IMM_IF and self.status_register.test(micro.test)
        ):
            return self.immediate()
        if micro.pc is PcOp.T:
            return self.data_stack.peek()
        if micro.pc is PcOp.R:
            return self.return_stack.peek()
        return self.program_counter

    def divide(self, op: AluOp, a: int, b: int) -> int:
        dividend, divisor = to_signed(a), to_signed(b)
        if divisor == 0:
            raise ZeroDivisionError("division by zero")
        quotient = abs(dividend) // abs(divisor)
        if (dividend < 0) != (divisor < 0):
            quotient = -quotient
        if op is AluOp.DIV:
            return to_unsigned(quotient)
        return to_unsigned(dividend - quotient * divisor)

    def alu_result(self, op: AluOp) -> tuple[int, Flags]:
        b = self.data_stack.peek()
        a = self.data_stack.peek(1) if op is not AluOp.PASS_T else 0
        carry = False
        overflow = False
        if op is AluOp.ADD:
            full = a + b
            result = full & WORD_MASK
            carry = full > WORD_MASK
            overflow = bool((a ^ result) & (b ^ result) & SIGN_BIT)
        elif op is AluOp.SUB:
            result = (a - b) & WORD_MASK
            carry = a < b
            overflow = bool((a ^ b) & (a ^ result) & SIGN_BIT)
        elif op is AluOp.MUL:
            result = to_unsigned(to_signed(a) * to_signed(b))
        elif op in (AluOp.DIV, AluOp.MOD):
            result = self.divide(op, a, b)
        elif op is AluOp.AND:
            result = a & b
        elif op is AluOp.OR:
            result = a | b
        elif op is AluOp.XOR:
            result = a ^ b
        elif op is AluOp.SHL:
            result = to_unsigned(a << (b & 31))
        elif op is AluOp.SHR:
            result = a >> (b & 31)
        elif op is AluOp.PASS_T:
            result = b
        else:
            raise ValueError(f"bad ALU operation: {op}")
        return result, Flags(n=bool(result & SIGN_BIT), z=result == 0, v=overflow, c=carry)

    def stack_value(self, micro: Microinstruction, result: int, memory_data: int) -> int:
        if micro.source is Source.IMM:
            return self.immediate()
        if micro.source is Source.T:
            return self.data_stack.peek()
        if micro.source is Source.S:
            return self.data_stack.peek(1)
        if micro.source is Source.R:
            return self.return_stack.peek()
        if micro.source is Source.MEM:
            return memory_data
        if micro.source is Source.BOOL:
            return WORD_MASK if self.status_register.test(micro.test) else 0
        return result

    def return_effect(self, op: ReturnOp) -> tuple[int, int | None]:
        if op is ReturnOp.POP:
            self.return_stack.check(1)
            return 1, None
        if op in (ReturnOp.PUSH_PC, ReturnOp.PUSH_T):
            self.return_stack.check(0, 1)
            return 0, self.program_counter if op is ReturnOp.PUSH_PC else self.data_stack.peek()
        return 0, None

    def snapshot(self) -> str:
        flags = self.status_register
        return (
            f"PC:{self.program_counter:#06x} SP:{self.data_stack.depth:3} "
            f"RSP:{self.return_stack.depth:3} T:{to_signed(self.data_stack.peek_or_zero())} "
            f"S:{to_signed(self.data_stack.peek_or_zero(1))} "
            f"R:{self.return_stack.peek_or_zero():#x} "
            f"IR:{self.instruction_register:#010x} "
            f"NZVC:{int(flags.n)}{int(flags.z)}{int(flags.v)}{int(flags.c)}"
        )

    def tick(self, micro: Microinstruction, memory_data: int) -> None:
        remove, add = STACK_EFFECT[micro.stack]
        self.data_stack.check(remove, add)
        r_remove, r_value = self.return_effect(micro.rstack)
        pc = self.next_pc(micro)
        result, flags = (
            self.alu_result(micro.alu) if micro.alu is not AluOp.NONE else (0, self.status_register)
        )
        if micro.stack is StackOp.SWAP:
            self.data_stack.swap()
        else:
            value = self.stack_value(micro, result, memory_data) if add else None
            self.data_stack.update(remove, value)
        self.return_stack.update(r_remove, r_value)
        self.program_counter = pc
        if micro.mem is MemOp.FETCH:
            self.instruction_register = memory_data
        if micro.latch_sr:
            self.status_register = flags

    @staticmethod
    def opcode(word: int) -> int:
        return word >> OPCODE_SHIFT
