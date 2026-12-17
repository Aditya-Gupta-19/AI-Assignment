from io import BytesIO

import pytest

from app.parser import InvalidCSV, parse


def test_utf8():
    data = b"\xef\xbb\xbf name , email \r\n\r\n A ,A+tag@Example.ORG\r\n"
    user, = parse(BytesIO(data))
    assert user.name == "A"
    assert user.email == "A+tag@example.org"
    assert user.email_key == "a+tag@example.org"


@pytest.mark.parametrize("data", [
    b"", b"email,name", b"name,email,extra", b"name,name", b"name,email\n",
    b"name,email\nname,email", b"name,email\nx", b"name,email\nx,y,z",
    b"name,email\n,", b"name,email\n  ", b"name,email\n\xff,x",
    b'name,email\n"unclosed,x@example.org', b'name,email\n"closed"x,x@example.org',
    b"name,email\n" + b"x"*121 + b",x@example.org",
    b"name,email\na,a@example.org\nb,A@example.org",
])
def test_invalid(data):
    with pytest.raises(InvalidCSV):
        parse(BytesIO(data))


def test_bounded_report():
    data = b'name,email\n"two\nlines",a@example.org\n' + b"x,bad\n"*22
    with pytest.raises(InvalidCSV) as caught:
        parse(BytesIO(data))
    report = caught.value.report
    assert report.total_errors == 23
    assert len(report.errors) == 20
    assert report.errors[0].line == 3
    assert report.errors[1].line == 4


def test_rows():
    with pytest.raises(InvalidCSV) as caught:
        parse(BytesIO(b"name,email\n" + b"bad\n"*5001))
    assert caught.value.status == 413


def test_quotes_inside_names():
    user, = parse(BytesIO(b'name,email\n"Jo ""JJ""",j@example.org'))
    assert user.name == 'Jo "JJ"'
    with pytest.raises(InvalidCSV):
        parse(BytesIO(b'name,email\nJo"JJ,j@example.org'))


def test_invalid_encoding_line():
    with pytest.raises(InvalidCSV) as caught:
        parse(BytesIO(b"name,email\r\nA,a@example.org\r\nB,\xff"))
    assert caught.value.report.errors[0].line == 3
