"""SeatDesk algorithms toolkit: plain Python, standard library only."""
import math


def merge_sorted(a, b, key=lambda x: x):
    """Merge two lists that are each sorted by `key` into one new sorted list.
    On equal keys the element from `a` comes first. Two pointers, one pass: O(n + m)."""
    merged = []
    i = j = 0
    while i < len(a) and j < len(b):
        if key(a[i]) <= key(b[j]):  # <= keeps a's element first on a tie
            merged.append(a[i])
            i += 1
        else:
            merged.append(b[j])
            j += 1
    merged.extend(a[i:])  # at most one of these two still has elements
    merged.extend(b[j:])
    return merged


def second_highest_fare(fares):
    """Second-largest distinct value, or None when there are fewer than two distinct values.
    One pass keeping the largest and second largest: O(n), no sorting."""
    first = second = None
    for fare in fares:
        if first is None or fare > first:
            second, first = first, fare
        elif fare == first:
            continue  # a repeat of the largest is not a new distinct value
        elif second is None or fare > second:
            second = fare
    return second


def duplicate_bookings(bookings):
    """Sorted (passenger_id, trip_id) pairs that occur more than once. One pass with a dict: O(n)."""
    counts = {}
    for booking in bookings:
        pair = (booking["passenger_id"], booking["trip_id"])
        counts[pair] = counts.get(pair, 0) + 1
    return sorted(pair for pair, count in counts.items() if count > 1)


def pairs_for_budget_nested(fares, budget):
    """Every index pair (i, j), i < j, with fares[i] + fares[j] == budget, and the number of
    pair comparisons made. Two nested loops: O(n^2)."""
    pairs = []
    comparisons = 0
    for i in range(len(fares)):
        for j in range(i + 1, len(fares)):
            comparisons += 1
            if fares[i] + fares[j] == budget:
                pairs.append((i, j))
    return pairs, comparisons


def pairs_for_budget_hashed(fares, budget):
    """Same pairs as the nested version, and the number of dictionary lookups made (one per fare).
    A dict maps each fare value to the earlier indices that hold it: O(n) for the pass."""
    earlier = {}  # fare value -> list of indices seen so far
    pairs = []
    lookups = 0
    for j, fare in enumerate(fares):
        lookups += 1
        for i in earlier.get(budget - fare, []):
            pairs.append((i, j))
        earlier.setdefault(fare, []).append(j)  # added after the lookup, so i < j always
    pairs.sort()  # the pass finds pairs ordered by j; return them ordered by (i, j)
    return pairs, lookups


def cosine_similarity(a, b):
    """Dot product of the two vectors divided by the product of their magnitudes.
    Returns 0.0 when either vector has magnitude 0. Written by hand: no library."""
    dot = sum(x * y for x, y in zip(a, b))
    magnitude_a = math.sqrt(sum(x * x for x in a))
    magnitude_b = math.sqrt(sum(y * y for y in b))
    if magnitude_a == 0 or magnitude_b == 0:
        return 0.0
    return dot / (magnitude_a * magnitude_b)
