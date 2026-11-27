from isa import IMAGE_LIMIT, WORD_MASK

RAM_LATENCY = 10
RAM_BLOCK_WORDS = 4
RAM_BLOCK_BYTES = RAM_BLOCK_WORDS * 4


class Ram:
    def __init__(self) -> None:
        self.words = [0] * (IMAGE_LIMIT // 4)

    def read(self, address: int) -> int:
        if address < 0 or address >= IMAGE_LIMIT:
            raise ValueError(f"address {address:#04x} out of range")
        word_index = address // 4
        return self.words[word_index]

    def read_block(self, address: int) -> list[int]:
        if address < 0 or address >= IMAGE_LIMIT:
            raise ValueError(f"block address {address:#06x} out of range")
        if address % RAM_BLOCK_BYTES:
            raise ValueError(f"unaligned block address {address:#06x}")
        word_index = address // 4
        words = self.words[word_index : word_index + RAM_BLOCK_WORDS]
        return words + [0] * (RAM_BLOCK_WORDS - len(words))

    def write(self, address: int, value: int) -> None:
        if address < 0 or address >= IMAGE_LIMIT:
            raise ValueError(f"address {address:#04x} out of range")
        word_index = address // 4
        self.words[word_index] = value & WORD_MASK

    def load_image(self, image: list[int], base: int = 0) -> None:
        if base < 0 or base % 4 or base + len(image) * 4 > IMAGE_LIMIT:
            raise ValueError("image does not fit into RAM at the given base address")
        for offset, word in enumerate(image):
            self.write(base + offset * 4, word)
