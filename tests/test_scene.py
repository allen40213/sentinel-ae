from sentinel_ae.scene import findings, relative_query


def test_findings_flag_unlabeled_and_small_targets(fixture):
    f = findings(fixture.observe("t"))
    crit = {(x.criterion, x.evidence[0]) for x in f}
    assert ("4.1.2", "icon") in crit and ("2.5.8", "icon") in crit
    assert all(x.manual_review_required or x.evaluator == "heuristic" for x in f)


def test_relative_query(fixture):
    obs = fixture.observe("t")
    assert relative_query(obs, "Next", "right") == "button 'Submit'"
    assert "below" in relative_query(obs, "Submit", "below") or "Nothing" in relative_query(obs, "Submit", "below")


def test_edges_include_label_for(fixture):
    obs = fixture.observe("t")
    assert any(e.kind.value == "label_for" and e.src == "lbl-project" and e.dst == "project" for e in obs.edges)
