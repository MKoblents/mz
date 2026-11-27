import pytest

from isa import IMAGE_LIMIT, IN_PORT, MEMORY_BYTES, OUT_PORT, Opcode
from memory.io_ports import IOPorts
from memory.memory_system import MemorySystem
from memory.ram import RAM_BLOCK_BYTES, RAM_LATENCY, Ram
from translation.image import build_image
from translation.models import Instr, TranslationError


def test_image_can_fill_ram_up_to_ports() -> None:
    data = [0] * (IMAGE_LIMIT // 4 - 2)
    data[-1] = 42
    image = build_image([Instr(Opcode.JMP)], [Instr(Opcode.HALT)], data, [""] * len(data))
    assert len(image.words) * 4 == IN_PORT
    assert (IN_PORT, OUT_PORT) == (0xFFF8, 0xFFFC)

    ram = Ram()
    ram.load_image(image.words)
    assert ram.read(IN_PORT - 4) == 42

    data.append(0)
    with pytest.raises(TranslationError, match="program does not fit into memory"):
        build_image([Instr(Opcode.JMP)], [Instr(Opcode.HALT)], data, [""] * len(data))


def test_ram_rejects_image_overlapping_ports() -> None:
    ram = Ram()
    ram.write(IN_PORT - 4, 42)
    with pytest.raises(ValueError, match="image does not fit"):
        ram.load_image([1, 2], base=IN_PORT - 4)
    assert ram.read(IN_PORT - 4) == 42
    with pytest.raises(ValueError, match="out of range"):
        ram.read(IN_PORT)
    with pytest.raises(ValueError, match="out of range"):
        ram.write(OUT_PORT, 9)


@pytest.mark.parametrize("cache_enabled", [True, False])
def test_ram_and_ports_in_last_memory_block(cache_enabled: bool) -> None:
    io = IOPorts("A")
    memory = MemorySystem(io, cache_enabled=cache_enabled)
    block = MEMORY_BYTES - RAM_BLOCK_BYTES
    memory.ram.write(block, 11)
    memory.ram.write(IN_PORT - 4, 29)
    assert memory.ram.read_block(block) == [11, 29, 0, 0]

    for _ in range(RAM_LATENCY - 1):
        assert memory.tick(block, 0, read=True, write=False) == (0, False)
    assert memory.tick(block, 0, read=True, write=False) == (11, True)

    latency = 1 if cache_enabled else RAM_LATENCY
    for _ in range(latency - 1):
        assert memory.tick(IN_PORT - 4, 0, read=True, write=False) == (0, False)
    assert memory.tick(IN_PORT - 4, 0, read=True, write=False) == (29, True)

    stats = memory.cache.hits, memory.cache.misses
    assert memory.tick(IN_PORT, 0, read=True, write=False) == (ord("A"), True)
    assert memory.tick(OUT_PORT, ord("B"), read=False, write=True) == (0, True)
    assert io.output == ["B"]
    assert (memory.cache.hits, memory.cache.misses) == stats
