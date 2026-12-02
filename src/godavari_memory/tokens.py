def count_tokens(text: str) -> int:
    return len(text.split())


def trim_to_tokens(lines: list[str], budget: int) -> list[str]:
    out, used = [], 0
    for line in lines:
        cost = count_tokens(line)
        if used + cost > budget:
            break
        out.append(line)
        used += cost
    return out
