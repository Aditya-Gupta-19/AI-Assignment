from statistics import fmean

from .client import Source
from .schemas import Summary


def summarize(source: Source) -> Summary:
    items = source.fetch().items
    average = fmean(item.score for item in items) if items else None
    return Summary(count=len(items), average=average, items=items)
