"""Small helper for order-preserving concurrent mapping."""

from collections.abc import Callable, Sequence
from concurrent.futures import ThreadPoolExecutor, as_completed


def map_concurrent[T, R](
    func: Callable[[T], R],
    items: Sequence[T],
    *,
    concurrency: int = 8,
    on_result: Callable[[], None] | None = None,
) -> list[R]:
    """Apply *func* to each item concurrently, preserving input order.

    Results map 1:1 to *items* (same length, same order). A worker exception
    propagates out of this call. *on_result* (if given) is called once per
    completed item, for progress bars.
    """
    if not items:
        return []
    slots: list[R] = [None] * len(items)  # type: ignore[list-item]  # every slot is filled below
    with ThreadPoolExecutor(max_workers=max(1, concurrency)) as executor:
        futures = {executor.submit(func, item): index for index, item in enumerate(items)}
        for future in as_completed(futures):
            index = futures[future]
            slots[index] = future.result()
            if on_result is not None:
                on_result()
    return slots
