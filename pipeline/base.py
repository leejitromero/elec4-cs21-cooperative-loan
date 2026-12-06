from abc import ABC, abstractmethod


class PipelineError(ValueError):
    """Invalid input for a pipeline stage."""


class PipelineStage(ABC):
    def __init__(self, name):
        self.name = name
        self._notes = []

    @abstractmethod
    def run(self, records):
        """Transform records using the shared stage interface."""

    def require_list(self, records):
        if not isinstance(records, list) or any(not isinstance(r, dict) for r in records):
            raise PipelineError(f'{self.name}: expected a list of record objects.')


def recursive_total(values):
    """Balanced recursion aggregates stored batches in O(n), O(log n) stack depth."""
    def subtotal(left, right):
        if left >= right:
            return 0.0
        if right - left == 1:
            return float(values[left])
        mid = (left + right) // 2
        return subtotal(left, mid) + subtotal(mid, right)
    return subtotal(0, len(values))
