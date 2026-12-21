from pathlib import Path

import pytest

from simulator.avt import NodeTrace, load_avt, parse_line, with_sessions

EXAMPLE = """# Example .avt file
# Lines beginning with # are comments.
128.2.1.2       2    0.0 1.0 5.6 17
136.152.132.74 0
127.0.0.1       1    500 10000
"""


def test_load_example_from_documentation(tmp_path):
    path = tmp_path / "example.avt"
    path.write_text(EXAMPLE, encoding="utf-8")

    traces = load_avt(path)

    assert [t.node_id for t in traces] == ["128.2.1.2", "136.152.132.74", "127.0.0.1"]
    assert traces[0].sessions == ((0.0, 1.0), (5.6, 17.0))
    assert traces[1].sessions == ()
    assert traces[2].sessions == ((500.0, 10000.0),)


def test_online_time():
    trace = NodeTrace("a", ((0.0, 1.0), (5.6, 17.0)))
    assert trace.online_time() == pytest.approx(12.4)


def test_offline_intervals_include_edges_of_window():
    trace = NodeTrace("a", ((10.0, 20.0), (30.0, 40.0)))
    assert trace.offline_intervals(0.0, 50.0) == [(0.0, 10.0), (20.0, 30.0), (40.0, 50.0)]


def test_offline_intervals_node_always_online():
    trace = NodeTrace("a", ((0.0, 100.0),))
    assert trace.offline_intervals(0.0, 100.0) == []


def test_offline_intervals_node_without_sessions():
    trace = NodeTrace("a", ())
    assert trace.offline_intervals(0.0, 100.0) == [(0.0, 100.0)]


def test_offline_intervals_clip_to_window():
    trace = NodeTrace("a", ((0.0, 15.0), (30.0, 80.0)))
    assert trace.offline_intervals(10.0, 50.0) == [(15.0, 30.0)]


def test_wrong_session_count_raises():
    with pytest.raises(ValueError):
        parse_line("node 2 0 1", 7)


def test_end_before_start_raises():
    with pytest.raises(ValueError):
        parse_line("node 1 10 5", 1)


def test_overlapping_sessions_raise():
    with pytest.raises(ValueError):
        parse_line("node 2 0 10 5 20", 1)


def test_with_sessions_filters_empty_nodes():
    traces = [NodeTrace("a", ()), NodeTrace("b", ((0.0, 1.0),))]
    assert [t.node_id for t in with_sessions(traces)] == ["b"]


REAL = Path("data/raw/availability-0.3/traces")


@pytest.mark.skipif(not (REAL / "microsoft.avt").exists(), reason="траси не завантажено")
def test_real_microsoft_trace():
    traces = load_avt(REAL / "microsoft.avt")
    assert len(traces) == 51663
    assert len(with_sessions(traces)) == 51547


@pytest.mark.skipif(not (REAL / "skype.avt").exists(), reason="траси не завантажено")
def test_real_skype_trace():
    traces = load_avt(REAL / "skype.avt")
    assert len(traces) == 2081
