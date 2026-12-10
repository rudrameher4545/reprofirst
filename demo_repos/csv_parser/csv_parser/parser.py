def parse_line(line: str) -> list[str]:
    # BUG: splits naively on commas and fails when commas appear inside double quotes
    return [cell.strip() for cell in line.split(",")]


def parse(text: str) -> list[dict[str, str]]:
    lines = [l for l in text.strip().splitlines() if l.strip()]
    if not lines:
        return []
    header = parse_line(lines[0])
    rows = []
    for line in lines[1:]:
        cells = parse_line(line)
        if len(cells) != len(header):
            raise ValueError(f"Row has {len(cells)} cells, expected {len(header)}")
        rows.append(dict(zip(header, cells)))
    return rows
