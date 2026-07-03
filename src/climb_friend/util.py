"""Small shared helpers with no domain dependencies."""


def debounce(flags: list[bool], k: int) -> list[bool]:
    """Suppress state changes shorter than `k` consecutive opposite readings.

    Starts in the state of the first flag. Switches to the opposite state only
    after seeing `k` opposite readings in a row (then resets the counter).
    """
    if not flags:
        return []
    k = max(1, k)
    out: list[bool] = []
    state = flags[0]
    opposite = 0
    for f in flags:
        if f == state:
            opposite = 0
        else:
            opposite += 1
            if opposite >= k:
                state = f
                opposite = 0
        out.append(state)
    return out
