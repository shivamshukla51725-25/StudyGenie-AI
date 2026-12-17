def split_into_chunks(text, size):
    """Text ko lagbhag `size` akshar ke hisson me baantna, line ke beech me kaate bina."""
    chunks, current = [], ""
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        # bahut lambi line ko bhi todna padega
        while len(line) > size:
            cut = line.rfind(" ", 0, size)
            if cut <= 0:
                cut = size
            piece, line = line[:cut], line[cut:].lstrip()
            if current:
                chunks.append(current)
                current = ""
            chunks.append(piece)
        if current and len(current) + len(line) + 1 > size:
            chunks.append(current)
            current = ""
        current = (current + "\n" + line) if current else line
    if current:
        chunks.append(current)
    return chunks


def pick_chunks(chunks, max_chunks):
    """Agar hisse zyada hain to poori PDF me barabar doori se chun lo (sirf shuruaat nahi)."""
    if len(chunks) <= max_chunks:
        return chunks
    if max_chunks == 1:
        return [chunks[0]]
    last = len(chunks) - 1
    idx = [round(i * last / (max_chunks - 1)) for i in range(max_chunks)]
    return [chunks[i] for i in idx]
