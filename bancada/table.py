"""Plain-text tables for the terminal."""


def format_euros(cents):
    """12345 -> '123,45 €' (Portuguese number format)."""
    text = f"{cents / 100:,.2f}"  # '1,234.50'
    return text.replace(",", " ").replace(".", ",") + " €"


def format_cell(header, value):
    """Turn one value into text; columns ending in _cent are money."""
    if value is None:
        return "-"
    if header.endswith("_cent"):
        return format_euros(value)
    return str(value)


def format_table(headers, rows):
    """Return the rows as an aligned text table (numbers to the right)."""
    cells = [[format_cell(h, value) for h, value in zip(headers, row)] for row in rows]
    widths = [max(len(line[i]) for line in [headers] + cells) for i in range(len(headers))]
    numeric = [bool(rows) and all(isinstance(row[i], (int, float)) for row in rows)
               for i in range(len(headers))]

    def render(line):
        parts = [text.rjust(width) if right else text.ljust(width)
                 for text, width, right in zip(line, widths, numeric)]
        return "  ".join(parts).rstrip()

    lines = [render(headers), "  ".join("-" * width for width in widths)]
    lines += [render(line) for line in cells]
    lines.append(f"({len(rows)} linha{'s' if len(rows) != 1 else ''})")
    return "\n".join(lines)
