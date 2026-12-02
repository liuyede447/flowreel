import json
import threading

from flowreel.state import DONE, PENDING, EpisodeState


def test_default_is_pending(tmp_path):
    st = EpisodeState(tmp_path)
    assert st.get("videos", "A") == {"status": PENDING, "attempts": 0}


def test_update_persists_and_reloads(tmp_path):
    EpisodeState(tmp_path).update("videos", "A", status=DONE, media_id="m1")
    again = EpisodeState(tmp_path)
    assert again.status("videos", "A") == DONE
    assert again.get("videos", "A")["media_id"] == "m1"
    assert not (tmp_path / "state.json.tmp").exists()


def test_concurrent_updates_keep_valid_json(tmp_path):
    st = EpisodeState(tmp_path)

    def worker(prefix):
        for i in range(50):
            st.update("videos", f"{prefix}{i}", status=DONE, attempts=i)

    threads = [threading.Thread(target=worker, args=(p,)) for p in "abcd"]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    data = json.loads((tmp_path / "state.json").read_text(encoding="utf-8"))
    assert len(data["stages"]["videos"]) == 200
    assert st.summary("videos") == {DONE: 200}


def test_reset_removes_entry(tmp_path):
    st = EpisodeState(tmp_path)
    st.update("images", "A", status=DONE)
    st.reset("images", "A")
    assert EpisodeState(tmp_path).status("images", "A") == PENDING
