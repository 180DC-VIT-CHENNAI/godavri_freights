def count_tokens(text: str) -> int:
    if not text:
        return 0
    return max(len(text) // 4, len(text.split()))


def trim_to_tokens(lines: list[str], budget: int) -> list[str]:
    out, used = [], 0
    for line in lines:
        cost = count_tokens(line)
        if used + cost > budget:
            continue
        out.append(line)
        used += cost
    return out


def fits_budget(text: str, budget: int) -> bool:
    return count_tokens(text) <= budget
