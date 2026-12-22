from koa.core.io_utils import FileArtifactStore, read_json, set_artifact_store, write_json
from koa.workflows.pipeline import DocumentSource, PipelineBox, PipelineState


class _Tickets(DocumentSource):
    def __init__(self, docs):
        self.docs = docs

    def fetch_documents(self, box: PipelineBox):
        return list(self.docs)


def test_signature_is_stable_and_order_independent() -> None:
    src = _Tickets([])
    assert src.signature({"id": 1, "text": "a", "status": "open"}) == src.signature(
        {"status": "open", "text": "a", "id": 1}
    )
    assert src.signature({"id": 1, "text": "a"}) != src.signature({"id": 1, "text": "b"})


def test_select_changed_keeps_new_and_modified_documents() -> None:
    docs = [{"id": 1, "text": "same"}, {"id": 2, "text": "edited"}, {"id": 3, "text": "new"}]
    src = _Tickets(docs)
    known = {"1": src.signature({"id": 1, "text": "same"}), "2": src.signature({"id": 2, "text": "old"})}

    changed = src.select_changed(src.fetch_documents(PipelineBox()), known)

    assert [d["id"] for d in changed] == [2, 3]


def test_pipeline_state_round_trip(tmp_path) -> None:
    state = PipelineState.load("tickets", root=tmp_path)
    assert state.get_cursor("api") is None and not state.is_built("area-a")

    state.set_cursor("api", "2026-12-21")
    state.mark_built("area-a", documents=10)
    state.record_run("construction", "run-1", cost_usd=1.5)
    state.save()

    again = PipelineState.load("tickets", root=tmp_path)
    assert again.get_cursor("api") == "2026-12-21"
    assert again.is_built("area-a") and again.built()["area-a"]["documents"] == 10
    assert again.data["runs"][-1]["run_id"] == "run-1"


def test_file_artifact_store_persists_json_on_disk(tmp_path) -> None:
    set_artifact_store(FileArtifactStore())
    try:
        target = tmp_path / "run" / "pipeline_run.json"
        write_json(target, {"run_id": "r1", "stages": {"a": 1}})
        assert target.exists()
        assert read_json(target) == {"run_id": "r1", "stages": {"a": 1}}
    finally:
        set_artifact_store(None)
