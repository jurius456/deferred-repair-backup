"""Читання трас доступності у форматі .avt (Repository of Availability Traces).

Рядок файлу: <id вузла> <n> <початок_1> <кінець_1> ... <початок_n> <кінець_n>.
Час у секундах. Сесія — неперервний інтервал, коли вузол був online.
Рядки, що починаються з '#', і порожні рядки пропускаються.
"""

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class NodeTrace:
    """Історія доступності одного вузла."""

    node_id: str
    sessions: tuple[tuple[float, float], ...]  # інтервали online (початок, кінець)

    def online_time(self) -> float:
        """Сумарний час online, секунди."""
        return sum(end - start for start, end in self.sessions)

    def offline_intervals(
        self, window_start: float, window_end: float
    ) -> list[tuple[float, float]]:
        """Інтервали offline у вікні спостереження.

        Усі проміжки поза сесіями всередині вікна вважаються offline
        (попереднє рішення, див. docs/decisions.md).
        """
        gaps = []
        cursor = window_start
        for start, end in self.sessions:
            start = max(start, window_start)
            end = min(end, window_end)
            if end <= start:
                continue  # сесія поза вікном
            if start > cursor:
                gaps.append((cursor, start))
            cursor = max(cursor, end)
        if cursor < window_end:
            gaps.append((cursor, window_end))
        return gaps


def parse_line(line: str, line_number: int = 0) -> NodeTrace:
    """Розбирає один рядок запису вузла. Піднімає ValueError, якщо формат порушено."""
    parts = line.split()
    if len(parts) < 2:
        raise ValueError(f"рядок {line_number}: очікується щонайменше id і кількість сесій")

    node_id = parts[0]
    try:
        n = int(parts[1])
        numbers = [float(x) for x in parts[2:]]
    except ValueError as err:
        raise ValueError(f"рядок {line_number}: некоректне число") from err

    if n < 0 or len(numbers) != 2 * n:
        raise ValueError(
            f"рядок {line_number}: заявлено {n} сесій, але чисел {len(numbers)}"
        )

    sessions = tuple((numbers[i], numbers[i + 1]) for i in range(0, len(numbers), 2))
    previous_end = float("-inf")
    for start, end in sessions:
        if end < start:
            raise ValueError(f"рядок {line_number}: кінець сесії раніше за початок")
        if start < previous_end:
            raise ValueError(f"рядок {line_number}: сесії перетинаються або йдуть не за порядком")
        previous_end = end

    return NodeTrace(node_id=node_id, sessions=sessions)


def load_avt(path: str | Path) -> list[NodeTrace]:
    """Читає файл .avt і повертає список вузлів."""
    traces = []
    with open(path, encoding="utf-8") as file:
        for line_number, line in enumerate(file, start=1):
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            traces.append(parse_line(line, line_number))
    return traces


def with_sessions(traces: list[NodeTrace]) -> list[NodeTrace]:
    """Залишає вузли, що мають хоча б одну сесію (вузли без сесій виключаються)."""
    return [trace for trace in traces if trace.sessions]
