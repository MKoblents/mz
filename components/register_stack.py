from isa import to_unsigned


class RegisterStack:
    def __init__(self, name: str, capacity: int) -> None:
        self.name = name
        self.words = [0] * capacity
        self.depth = 0

    def check(self, remove: int, add: int = 0) -> None:
        if self.depth < remove:
            raise ValueError(f"{self.name} stack underflow")
        if self.depth - remove + add > len(self.words):
            raise ValueError(f"{self.name} stack overflow")

    def peek(self, offset: int = 0) -> int:
        self.check(offset + 1)
        return self.words[self.depth - 1 - offset]

    def peek_or_zero(self, offset: int = 0) -> int:
        return self.peek(offset) if self.depth > offset else 0

    def update(self, remove: int, value: int | None = None) -> None:
        self.depth -= remove
        if value is not None:
            self.words[self.depth] = to_unsigned(value)
            self.depth += 1

    def swap(self) -> None:
        t, s = self.depth - 1, self.depth - 2
        self.words[t], self.words[s] = self.words[s], self.words[t]
