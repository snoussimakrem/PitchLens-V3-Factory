"""Layout-aware text extraction helpers for PDF and PowerPoint slides."""

import re


def _join_text(parts):
    return " ".join(" ".join(p.split()) for p in parts if p and p.strip()).strip()


def _columns(blocks, page_width):
    """Return a stable two-column split when block geometry supports one."""
    candidates = []
    text_blocks = [b for b in blocks if b[4].strip()]
    for left in text_blocks:
        for right in text_blocks:
            gap = right[0] - left[2]
            if gap >= page_width * 0.075:
                candidates.append((gap, (left[2] + right[0]) / 2))
    for gap, split in sorted(candidates, reverse=True):
        left = [b for b in text_blocks if b[2] < split]
        right = [b for b in text_blocks if b[0] > split]
        spanning = [b for b in text_blocks if b[0] <= split <= b[2]]
        if len(left) >= 2 and len(right) >= 2 and not spanning:
            left_y = [b[1] for b in left]
            right_y = [b[1] for b in right]
            # Separate columns must occupy overlapping vertical territory.
            if max(min(left_y), min(right_y)) <= min(max(left_y), max(right_y)):
                return split
    return None


def pdf_page_text(page):
    """Extract text in reading order, preserving tables and two-column layouts."""
    blocks = [b for b in page.get_text("blocks", sort=False) if len(b) >= 5 and b[4].strip()]
    split = _columns(blocks, page.rect.width)
    table_items = []
    try:
        found = page.find_tables()
        for table in found.tables:
            rows = table.extract()
            if rows:
                table_items.append((table.bbox, rows))
    except (AttributeError, ValueError, RuntimeError):
        pass

    def covered(b):
        x0, y0, x1, y1 = b[:4]
        return any(
            x0 >= box[0] - 2 and y0 >= box[1] - 2
            and x1 <= box[2] + 2 and y1 <= box[3] + 2
            for box, _ in table_items
        )

    blocks = [b for b in blocks if not covered(b)]
    out = []
    for box, rows in table_items:
        out.append((box[1], box[0], "[TABLE]\n" + "\n".join(
            " | ".join(_join_text([str(cell or "")]) for cell in row)
            for row in rows if any(cell for cell in row)
        )))

    if split is None:
        out.extend((b[1], b[0], b[4].strip()) for b in blocks)
        return "\n".join(t for _, _, t in sorted(out))

    spanning = [b for b in blocks if b[0] <= split <= b[2]]
    left = [b for b in blocks if b[2] < split]
    right = [b for b in blocks if b[0] > split]
    body_top = min([b[1] for b in left + right], default=0)
    body_bottom = max([b[3] for b in left + right], default=page.rect.height)
    for b in spanning:
        if b[1] < body_top:
            out.append((b[1], b[0], b[4].strip()))
        elif b[1] > body_bottom:
            out.append((b[1], b[0], b[4].strip()))
        else:
            out.append((b[1], b[0], b[4].strip()))
    if left:
        out.append((body_top, -1, "[LEFT COLUMN]\n" + "\n".join(
            b[4].strip() for b in sorted(left, key=lambda x: (x[1], x[0]))
        )))
    if right:
        out.append((body_top, split, "[RIGHT COLUMN]\n" + "\n".join(
            b[4].strip() for b in sorted(right, key=lambda x: (x[1], x[0]))
        )))
    return "\n".join(t for _, _, t in sorted(out))


def pptx_slide_text(slide):
    """Serialize slide shapes by position and preserve table rows and columns."""
    items = []
    for shape in slide.shapes:
        x, y = shape.left, shape.top
        if getattr(shape, "has_table", False):
            table = shape.table
            rows = [
                " | ".join(_join_text([cell.text]) for cell in row.cells)
                for row in table.rows
            ]
            items.append((y, x, "[TABLE]\n" + "\n".join(rows)))
        elif getattr(shape, "has_text_frame", False) and shape.text.strip():
            text = "\n".join(
                p.text for p in shape.text_frame.paragraphs if p.text.strip()
            )
            items.append((y, x, text.strip()))
    items.sort(key=lambda i: (i[0], i[1]))
    if len(items) < 4:
        return "\n".join(text for _, _, text in items)

    # Make side-by-side text boxes explicit when their vertical ranges overlap.
    left = [i for i in items if i[1] < 4_300_000]
    right = [i for i in items if i[1] >= 4_300_000]
    if len(left) >= 2 and len(right) >= 2:
        return "[LEFT COLUMN]\n" + "\n".join(i[2] for i in left) + "\n[RIGHT COLUMN]\n" + "\n".join(i[2] for i in right)
    return "\n".join(text for _, _, text in items)


def screen_slides(slides):
    """Mark only clear filler/template/promotional-only pages for exclusion."""
    excluded = {}
    placeholder = re.compile(
        r"\b(lorem ipsum|insert (?:text|title|logo|image|chart)|your company name|"
        r"replace (?:this|with)|sample text|placeholder|company tagline here|"
        r"click to edit)\b|\[[^\]]*(?:company|logo|title|text)[^\]]*\]",
        re.I,
    )
    cta = re.compile(
        r"\b(?:follow us|subscribe|download our app|scan (?:the )?qr|"
        r"join our mailing list|visit us at|connect with us|thank you|questions\?)\b",
        re.I,
    )
    business = re.compile(
        r"\b(?:customer|revenue|sales|paid|users|market|problem|solution|"
        r"product|growth|traction|team|funding|raise|ask|price|cost|"
        r"partner(?:ship)?|forecast|month|year|\$|€|£|TND|ARR|MRR)\b",
        re.I,
    )
    for index, slide in enumerate(slides, 1):
        text = slide.strip()
        if not text:
            excluded[index] = "blank / unreadable"
            continue
        if placeholder.search(text) and len(placeholder.findall(text)) >= 1:
            # A substantive slide containing a template remnant stays analyzable.
            if len(text) < 260 or len(placeholder.findall(text)) >= 2:
                excluded[index] = "template placeholder"
                continue
        if len(text) <= 260 and cta.search(text) and not business.search(text):
            excluded[index] = "promotional / closing slide"
    return excluded

