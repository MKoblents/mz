import logging
from enum import Enum

from isa import IN_PORT, MEMORY_BYTES, OUT_PORT
from memory.cache import Cache
from memory.io_ports import IOPorts
from memory.ram import RAM_BLOCK_BYTES, RAM_LATENCY, Ram

logger = logging.getLogger(__name__)


class State(Enum):
    IDLE = 0
    FILL = 1
    READ_RAM = 2
    WRITE_RAM = 3


class MemorySystem:
    def __init__(self, io: IOPorts, cache_enabled: bool = True) -> None:
        self.ram = Ram()
        self.cache = Cache()
        self.io = io
        self.cache_enabled = cache_enabled
        self.state = State.IDLE
        self.wait = 0
        self.pending_address = 0
        self.pending_data = 0

    def tick(self, address: int, write_data: int, read: bool, write: bool) -> tuple[int, bool]:
        if self.state is State.IDLE:
            if not (read or write):
                return 0, True
            self.check_address(address)
            if address in (OUT_PORT, IN_PORT):
                return self.access_io(address, write_data, read, write)
            self.pending_address = address
            self.pending_data = write_data
            self.wait = RAM_LATENCY - 1
            if write:
                if self.cache_enabled and self.cache.lookup(address):
                    logger.debug("CACHE write hit  addr=%#06x: write to RAM", address)
                else:
                    logger.debug("CACHE write miss addr=%#06x: write to RAM only", address)
                self.state = State.WRITE_RAM
                return 0, False
            if not self.cache_enabled:
                logger.debug("CACHE off: RAM read addr=%#06x", address)
                self.state = State.READ_RAM
                return 0, False
            if self.cache.lookup(address):
                logger.debug("CACHE read hit  addr=%#06x", address)
                self.cache.hits += 1
                self.wait = 0
                return self.cache.read_word(address), True
            logger.debug("CACHE read miss addr=%#06x: filling the line", address)
            self.cache.misses += 1
            self.cache.invalidate(address)
            self.state = State.FILL
            return 0, False
        self.wait -= 1
        if self.wait > 0:
            return 0, False
        completed = self.state
        self.state = State.IDLE
        if completed is State.WRITE_RAM:
            self.ram.write(self.pending_address, self.pending_data)
            if self.cache_enabled and self.cache.lookup(self.pending_address):
                self.cache.write_word(self.pending_address, self.pending_data)
            return 0, True

        line_base, offset = divmod(self.pending_address, RAM_BLOCK_BYTES)
        block_address = line_base * RAM_BLOCK_BYTES
        words = self.ram.read_block(block_address)
        if completed is State.FILL:
            logger.debug("CACHE fill line addr=%#06x: %d bytes", block_address, RAM_BLOCK_BYTES)
            self.cache.fill_line(block_address, words)
        return words[offset // 4], True

    def check_address(self, address: int) -> None:
        if address & 3:
            raise ValueError(f"unaligned access {address:#x}")
        if address >= MEMORY_BYTES or address < 0:
            raise ValueError(f"address out of range {address:#x}")

    def access_io(self, address: int, write_data: int, read: bool, write: bool) -> tuple[int, bool]:
        if write:
            if address != OUT_PORT:
                raise ValueError(f"bad output port {address:#x}")
            self.io.write_out(write_data)
            return 0, True
        if read:
            if address != IN_PORT:
                raise ValueError(f"bad input port {address:#x}")
            return self.io.read_in(), True
        return 0, False
