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

    *on_result* (if given) is called once per completed item, for progress bars.
    """
    if not items:
        return []
    results: list[R | None] = [None] * len(items)
    with ThreadPoolExecutor(max_workers=max(1, concurrency)) as executor:
        futures = {executor.submit(func, item): index for index, item in enumerate(items)}
        for future in as_completed(futures):
            index = futures[future]
            results[index] = future.result()
            if on_result is not None:
                on_result()
    return [r for r in results if r is not None]
