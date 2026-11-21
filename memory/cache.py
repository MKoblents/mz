from memory.ram import RAM_BLOCK_BYTES, RAM_BLOCK_WORDS

CACHE_BYTES = 1024
WORDS_PER_LINE = RAM_BLOCK_WORDS
LINE_BYTES = RAM_BLOCK_BYTES
CACHE_LINES = CACHE_BYTES // LINE_BYTES


class Cache:
    def __init__(self) -> None:
        self.tags = [0] * CACHE_LINES
        self.data = [[0] * WORDS_PER_LINE for _ in range(CACHE_LINES)]
        self.valid = [False] * CACHE_LINES
        self.hits = 0
        self.misses = 0

    def split_address(self, address: int) -> tuple[int, int, int]:
        line, offset = divmod(address, LINE_BYTES)
        tag, index = divmod(line, CACHE_LINES)
        return tag, index, offset // 4

    def lookup(self, address: int) -> bool:
        tag, index, _ = self.split_address(address)
        return self.valid[index] and self.tags[index] == tag

    def read_word(self, address: int) -> int:
        _, index, word = self.split_address(address)
        return self.data[index][word]

    def write_word(self, address: int, value: int) -> None:
        _, index, word = self.split_address(address)
        self.data[index][word] = value

    def invalidate(self, address: int) -> None:
        _, index, _ = self.split_address(address)
        self.valid[index] = False

    def fill_line(self, address: int, words: list[int]) -> None:
        tag, index, _ = self.split_address(address)
        self.data[index][:] = words
        self.tags[index] = tag
        self.valid[index] = True
