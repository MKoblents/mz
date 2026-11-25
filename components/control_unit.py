import logging

from components.data_path import DataPath
from memory.memory_system import MemorySystem
from microcode.microcode import NEXT, MemOp, Microinstruction

logger = logging.getLogger(__name__)


class ControlUnit:
    def __init__(
        self,
        rom: list[Microinstruction],
        decoder: dict[int, int],
        data_path: DataPath,
        memory: MemorySystem,
    ) -> None:
        self.rom = rom
        self.decoder = decoder
        self.data_path = data_path
        self.memory = memory
        self.mpc = 0
        self.mir = rom[0]
        self.halted = False
        self.ticks = 0

    def decoder_address(self, word: int) -> int:
        opcode = self.data_path.opcode(word)
        if opcode not in self.decoder:
            raise ValueError(f"unknown opcode {opcode:#04x}")
        return self.decoder[opcode]

    def get_next_mpc(self, micro: Microinstruction, memory_data: int) -> int:
        if micro.mem is MemOp.FETCH:
            return self.decoder_address(memory_data)
        return self.mpc + 1 if micro.addr == NEXT else micro.addr

    def snapshot(self, micro: Microinstruction, waiting: bool) -> str:
        state = "WAIT" if waiting else "EXEC"
        return (
            f"TICK: {self.ticks:6} MPC: {self.mpc:3} {micro.label:10} {state} "
            f"{self.data_path.snapshot()}"
        )

    def tick(self) -> None:
        micro = self.mir
        waiting = False
        data = 0
        if micro.mem is not MemOp.NONE:
            address, value = self.data_path.memory_operands(micro.mem)
            data, ready = self.memory.tick(
                address, value, micro.mem in (MemOp.FETCH, MemOp.LOAD), micro.mem is MemOp.STORE
            )
            waiting = not ready
        self.ticks += 1
        if logger.isEnabledFor(logging.DEBUG):
            logger.debug(self.snapshot(micro, waiting))
        if waiting:
            return
        if micro.halt:
            self.halted = True
            return
        next_mpc = self.get_next_mpc(micro, data)
        self.data_path.tick(micro, data)
        self.mpc = next_mpc
        self.mir = self.rom[next_mpc]

    def run(self, limit: int) -> None:
        while not self.halted and self.ticks < limit:
            self.tick()
