import json, io, zipfile
import pytest, httpx, pymupdf
import engine
from fastapi.testclient import TestClient
from app import app, example, ROOT

client = TestClient(app)


def upload(name, data):
    return client.post("/api/extract", files={"file": (name, data)})


def post(slides):
    return client.post("/api/review", json={"slides": slides})


@pytest.mark.parametrize("case", ["sample", "forecast"])
@pytest.mark.parametrize("ext", ["txt", "pdf", "pptx"])
def test_formats(case, ext):
    file = ROOT / "examples" / f"{case}.{ext}"
    res = upload(file.name, file.read_bytes())
    assert list(map(engine.clean, res.json()["slides"])) == list(map(engine.clean, example(case)["slides"]))


@pytest.mark.parametrize(
    "name,data,code",
    [
        ("fake.pdf", b"fake", 422),
        ("archive.pptx", b"zip", 422),
        ("x.exe", b"", 415),
        ("empty.txt", b"  ", 422),
        ("invalid.txt", b"\xff", 422),
        ("big.pdf", b"0" * (4 * 1024 * 1024 + 1), 413),
    ],
)
def test_bad(name, data, code):
    assert upload(name, data).status_code == code


@pytest.mark.parametrize("slides", [[], [""], [" "], ["a"] * 41, ["x" * 30001], [1]])
def test_bounds(slides):
    assert post(slides).status_code == 422


def test_blank():
    with pymupdf.open() as d:
        d.new_page()
        assert upload("scan.pdf", d.tobytes()).status_code == 422
        d.new_page().insert_text((50, 50), "Real text")
        assert upload("mixed.pdf", d.tobytes()).json()["slides"] == ["", "Real text"]


def test_no_key(monkeypatch):
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    assert not client.get("/api/status").json()["configured"]
    assert post(["new deck"]).status_code == 503


def test_forecast_pair():
    a, b = map(example, ["sample", "forecast"])
    assert [
        i for i, (x, y) in enumerate(zip(a["slides"], b["slides"]), 1) if x != y
    ] == [6]
    assert a["report"]["payment"] == "reported" and b["report"]["payment"] == "forecast"
    assert a["score"] > b["score"]


@pytest.mark.parametrize(
    "error",
    [
        "wrong number",
        "fake quote",
        "bad score",
        "missing risk",
        "no questions",
        "wrong type",
    ],
)
def test_reject(error):
    d = example("sample")
    r = d["report"]
    if error == "wrong number":
        r["fit"]["strength"]["slide"] = 2
    if error == "fake quote":
        r["story"]["weakness"]["quote"] = "invented sales of $9M"
    if error == "bad score":
        r["fit"]["score"] = 120
    if error == "missing risk":
        del r["fit"]["risk"]
    if error == "no questions":
        r["questions"] = []
    if error == "wrong type":
        r["story"]["score"] = True
    with pytest.raises(ValueError):
        engine.validate(json.dumps(r), d["slides"])


@pytest.mark.parametrize("case", ["sample", "forecast"])
@pytest.mark.parametrize("retry", [False, True])
def test_transport(monkeypatch, case, retry):
    d = example(case)
    calls = []

    def fake(url, headers, json, timeout):
        assert url == "https://openrouter.ai/api/v1/chat/completions"
        assert json["model"] == "openrouter/free"
        assert headers["Authorization"] == "Bearer fake-key"
        calls.append(1)
        content = "{}" if retry and len(calls) == 1 else raw
        return httpx.Response(
            200,
            json={"model": "simulated", "choices": [{"message": {"content": content}}]},
            request=httpx.Request("POST", url),
        )

    raw = json.dumps(d["report"])
    monkeypatch.setenv("OPENROUTER_API_KEY", "fake-key")
    monkeypatch.setattr(engine.httpx, "post", fake)
    res = post(d["slides"])
    assert res.json()["score"] == d["score"] and len(calls) == 1 + retry
    assert "fake-key" not in res.text


@pytest.mark.parametrize("code", [401, 403, 429, 500, 502])
def test_provider(monkeypatch, code):
    monkeypatch.setenv("OPENROUTER_API_KEY", "fake-key")
    monkeypatch.setattr(
        engine.httpx,
        "post",
        lambda url, **kwargs: httpx.Response(code, request=httpx.Request("POST", url)),
    )
    res = post(["test"])
    assert res.status_code == 503 and "fake-key" not in res.text


def test_fails_closed(monkeypatch):
    monkeypatch.setattr(engine, "infer", lambda messages: ("bad json", "fake"))
    assert post(["deck"]).status_code == 503


def test_retrieval():
    assert "conversion" in engine.retrieve(["paid subscription revenue"])[0]["lesson"]
    assert len(engine.retrieve(["unknown"])) == 3


def test_ui():
    assert "PitchLens" in client.get("/").text
    assert client.get("/.env").status_code == 404
    assert client.get("/api/example/missing").status_code == 404


def test_benchmark_roundtrip(tmp_path, monkeypatch):
    import benchmark

    def fake(messages):
        case = "forecast" if "expect all" in messages[1]["content"] else "sample"
        return json.dumps(example(case)["report"]), "simulated"

    monkeypatch.setattr(engine, "infer", fake)
    assert benchmark.run(False, 1, tmp_path, 0)
    assert len(json.loads((tmp_path / "results.json").read_text())) == 2
    assert len(benchmark.cases()) == 7


def test_corrupt_reference(monkeypatch):
    monkeypatch.setattr(
        engine,
        "infer",
        lambda _: (json.dumps(example("sample")["report"]), "simulated"),
    )
    assert post(example("forecast")["slides"]).status_code == 503


def test_provider_timeout(monkeypatch):
    def timeout(*a, **kw):
        raise httpx.ReadTimeout("timeout")

    monkeypatch.setenv("OPENROUTER_API_KEY", "fake-key")
    monkeypatch.setattr(engine.httpx, "post", timeout)
    assert post(["hello"]).status_code == 503


def test_groq_uses_strict_report_schema(monkeypatch):
    captured = {}

    def fake(url, headers, json, timeout):
        captured.update(json)
        return httpx.Response(
            200,
            json={"model": "simulated", "choices": [{"message": {"content": "{}"}}]},
            request=httpx.Request("POST", url),
        )

    monkeypatch.setenv("GROQ_API_KEY", "fake-key")
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    monkeypatch.setattr(engine.httpx, "post", fake)
    engine.infer([])
    response_format = captured["response_format"]
    assert response_format["type"] == "json_schema"
    assert response_format["json_schema"]["strict"] is True
    assert captured["max_tokens"] == 12000

    def check_objects(schema):
        if isinstance(schema, list):
            for item in schema:
                check_objects(item)
        elif isinstance(schema, dict):
            if schema.get("type") == "object":
                assert schema["additionalProperties"] is False
                assert set(schema["required"]) == set(schema.get("properties", {}))
            for child in schema.values():
                check_objects(child)

    check_objects(response_format["json_schema"]["schema"])

def test_unexpected_review_error(monkeypatch):
    def fail(_):
        raise RuntimeError("private detail")

    class BrokenGraph:
        invoke = staticmethod(fail)

    monkeypatch.setattr(app, "graph", BrokenGraph())
    response = post(["hello"])
    assert response.status_code == 503
    assert "private detail" not in response.text
