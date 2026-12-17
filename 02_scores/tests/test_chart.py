import httpx
import pytest

from app.chart import draw, plt, save
from app.cli import main
from app.schemas import Summary


@pytest.fixture
def summary():
    return Summary(count=3, average=175/3, items=[
        {"student_id": f"S0{i}", "score": v} for i,v in enumerate([0,75,100], 1)
    ])


def test_geometry(summary):
    fig = draw(summary)
    try:
        axis = fig.axes[0]
        assert [bar.get_height() for bar in axis.patches] == [0,75,100]
        assert axis.get_ylim() == (0,100)
        assert axis.lines[0].get_ydata()[0] == 175/3
        assert axis.lines[0].get_linestyle() == "--"
        assert axis.get_legend() and axis.get_xlabel() and axis.get_ylabel()
    finally:
        plt.close(fig)


def test_cli(tmp_path, summary, capsys):
    output = tmp_path / "out.png"
    args = ["chart", "--output", str(output)]
    def run(data):
        return main(args, httpx.MockTransport(lambda r: httpx.Response(200, json=data)))
    assert run(dict(count=0, average=None, items=[])) == 0
    assert not output.exists()
    assert "No scores" in capsys.readouterr().out
    assert run(summary.model_dump()) == 0
    assert "58.33" in capsys.readouterr().out
    original = output.read_bytes()
    assert original.startswith(b"\x89PNG")
    assert run({}) == 1
    assert not capsys.readouterr().out
    assert output.read_bytes() == original
    assert not plt.get_fignums()


def test_failed_save(tmp_path, summary, monkeypatch):
    def fail(*args, **kwargs):
        raise OSError
    monkeypatch.setattr("matplotlib.figure.Figure.savefig", fail)
    with pytest.raises(OSError):
        save(summary, tmp_path / "out.png")
    assert not list(tmp_path.iterdir())
    assert not plt.get_fignums()
