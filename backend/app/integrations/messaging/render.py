"""Plain-text Telegram rendering shared by immediate and recovered replies."""

from unicodedata import category


def chunks(text, limit=4000):
    # Count UTF-16 units conservatively. Telegram entities use UTF-16 offsets.
    while text:
        end = 0
        units = 0
        for character in text:
            units += 2 if ord(character) > 0xFFFF else 1
            if units > limit:
                break
            end += 1
        if end == len(text):
            yield text
            return
        split = max(text.rfind("\n", 0, end), text.rfind(" ", 0, end)) + 1
        if split <= end // 2:
            split = end
            while split > 1 and (category(text[split]).startswith("M") or "\u200d" in text[split - 1 : split + 1]):
                split -= 1
        yield text[:split]
        text = text[split:]
