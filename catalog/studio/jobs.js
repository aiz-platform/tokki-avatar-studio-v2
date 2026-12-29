// Avatar Studio (a job of the server's followed to its end).
// One of the studio's scripts (catalog/viewer.html loads them in order): they share one scope, so what one
// declares at its top level the others use.
"use strict";

  async function pollJob(id) {
    const started = performance.now();
    for (;;) {
      try { rigJob = await fetchJson(`api/jobs/${id}`); }
      catch (e) { toast("진행 상태를 받지 못했습니다: " + e.message); return; }
      if (rigJob.state === "done" || rigJob.state === "failed") break;
      await new Promise((r) => setTimeout(r, 700));
    }
    try { await refreshManifest(); } catch { /* keep the old one */ }
    reportTiming(`job ${rigJob.action}`, performance.now() - started, { label: rigJob.label, state: rigJob.state });
    toast(rigJob.state === "done" ? `'${rigJob.label}' 생성 ${rigJob.message}` : `생성 실패: ${rigJob.message}`);
  }
