"""Kişisel veri temizliği (jobs.py): açılışta eski iş klasörleri, süresi dolan işler, DELETE. Gerçek yüz yok."""

import time

from jobs import JobManager


def ok_runner(inputs, out_dir, options, on_stage):
    (out_dir / "model.glb").write_bytes(b"glb")
    return {"level": "refined"}


def wait(m, jid, timeout=10):
    t = time.time()
    while time.time() - t < timeout:
        if m.get(jid).status in ("done", "error"):
            return m.get(jid)
        time.sleep(0.02)
    raise AssertionError("iş bitmedi")


def make(tmp_path, **kw):
    m = JobManager(ok_runner, tmp_path, **kw)
    m._attempt = lambda runner, job, inputs, tmp, on_stage: runner(inputs=inputs, out_dir=tmp,
                                                                    options=job.options, on_stage=on_stage)
    return m


def test_purge_on_start_removes_old_job_dirs(tmp_path):
    for sub in ("uploads", "outputs"):
        (tmp_path / sub / "j_20261205_120000_abcd").mkdir(parents=True)
        (tmp_path / sub / "j_20261205_120000_abcd" / "model.glb").write_bytes(b"x")
    (tmp_path / "outputs" / "elle_birakilan").mkdir()          # iş klasörü değil: dokunulmaz
    make(tmp_path)
    assert not (tmp_path / "outputs" / "j_20261205_120000_abcd").exists()
    assert not (tmp_path / "uploads" / "j_20261205_120000_abcd").exists()
    assert (tmp_path / "outputs" / "elle_birakilan").exists()


def test_purge_on_start_can_be_disabled(tmp_path):
    (tmp_path / "outputs" / "j_eski").mkdir(parents=True)
    make(tmp_path, purge_on_start=False)
    assert (tmp_path / "outputs" / "j_eski").exists()


def test_sweep_deletes_expired_jobs_only(tmp_path):
    m = make(tmp_path, ttl_s=3600)
    job = wait(m, m.submit({"front": b"x"}, {}).id)
    assert job.status == "done" and (tmp_path / "outputs" / job.id / "model.glb").exists()
    assert not (tmp_path / "uploads" / job.id).exists()          # fotoğraflar iş bitince silinir
    assert m.sweep(now=job.finished + 60) == []                  # süresi dolmadı
    assert m.sweep(now=job.finished + 3601) == [job.id]
    assert not (tmp_path / "outputs" / job.id).exists()
    assert job.id not in m.jobs


def test_sweep_disabled_without_ttl(tmp_path):
    m = make(tmp_path)
    job = wait(m, m.submit({"front": b"x"}, {}).id)
    assert m.sweep(now=job.finished + 10**9) == []
    assert (tmp_path / "outputs" / job.id).exists()


def test_delete_removes_outputs(tmp_path):
    m = make(tmp_path)
    job = wait(m, m.submit({"front": b"x"}, {}).id)
    m.delete(job.id)
    assert not (tmp_path / "outputs" / job.id).exists()
