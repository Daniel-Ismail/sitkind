from sitkind.storage import Store

def test_unknown_is_not_good_and_history_roundtrips(tmp_path):
    s=Store(tmp_path); s.add('unknown',.2); s.add('good',.2); s.add('adjust',.2); s.save()
    s2=Store(tmp_path)
    assert s2.week()[-1][1]==50
    s2.clear(); assert s2.week()[-1][1] is None

def test_time_gap_not_recorded(tmp_path):
    s=Store(tmp_path); s.add('good',3600)
    assert not s.days

def test_invalid_history_does_not_crash_dashboard(tmp_path):
    from datetime import date
    import json
    (tmp_path/'summary.json').write_text(json.dumps({date.today().isoformat():{'good':'invalid','adjust':float('nan'),'other':10},'bad-date':[]}),encoding='utf-8')
    s=Store(tmp_path)
    assert s.week()[-1][1] is None
    assert len(s.days)==1
