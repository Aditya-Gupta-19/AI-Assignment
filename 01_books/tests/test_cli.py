import httpx
import pytest

from app.cli import main


def test_commands(capsys):
    def handler(request):
        if request.method == "POST":
            assert request.url.path == "/books/import"
            return httpx.Response(200,json=dict(received=1,accepted=1,invalid=0,duplicate_in_batch=0))
        assert request.url.path == "/books"
        assert request.url.params["offset"] == "2"
        item = dict(work_id="OL1W",title="Title",authors=[],first_publish_year=None)
        return httpx.Response(200,json=dict(items=[item],limit=5,offset=2,total=3))
    transport = httpx.MockTransport(handler)
    assert main(["import","--query","book"],transport) == 0
    assert "accepted=1" in capsys.readouterr().out
    assert main(["list","--limit","5","--offset","2"],transport) == 0
    output = capsys.readouterr().out
    assert "Unknown" in output and "OL1W" in output


def test_empty_and_errors(capsys):
    empty = dict(items=[],total=0,limit=25,offset=0)
    assert main(["list"],httpx.MockTransport(lambda r:httpx.Response(200,json=empty))) == 0
    assert "No books" in capsys.readouterr().out
    def offline(request):
        raise httpx.ConnectError("private")
    assert main(["list"],httpx.MockTransport(offline)) == 1
    assert "private" not in capsys.readouterr().err
    with pytest.raises(SystemExit) as usage:
        main(["list","--offset","-1"])
    assert usage.value.code == 2


def test_service_error(capsys):
    def unavailable(request):
        return httpx.Response(503, json={"code": "busy", "message": "Try later."})

    assert main(["list"], httpx.MockTransport(unavailable)) == 1
    assert "Try later." in capsys.readouterr().err
