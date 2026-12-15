import stuck_tracker as st


def test_exclude_uids():
    evs = [{"uid": "1", "kind": "step"}, {"uid": "2", "kind": "step"}, {"kind": "step"}]
    assert [e.get("uid") for e in st.exclude_uids(evs, {1})] == ["2", None]
