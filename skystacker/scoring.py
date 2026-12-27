"""Points for dropping a brick: the better it lines up, the more it is worth."""

PERFECT, GOOD = 0.02, 0.05      # metres away from the ideal spot


def rate(offset, streak):
    """Returns (word, points, new streak). Perfect drops in a row are worth more and more."""
    offset = abs(offset)
    if offset <= PERFECT:
        return "Perfect!", 100 + 50 * min(streak, 8), streak + 1
    if offset <= GOOD:
        return "Good", 60, 0
    return "OK", 30, 0
