// Avatar Studio (a job of the server's followed to its end, its progress in the open tab).
// One of the studio's scripts (catalog/viewer.html loads them in order): they share one scope, so what one
// declares at its top level the others use.
"use strict";

  // A job's progress, in the bar over the tab that is open (each tab's own: 모션, 액팅, 리깅, 채팅): what it is doing
  // and how far, the bar filling as it goes; the bar's buttons are away till it is done.
  const jobBusy = () => !!rigJob && (rigJob.state === "queued" || rigJob.state === "running");
  // The server's job of action "delete" is two things: a 초기화 (deleteMotions: the motions stay in the list, their pieces
  // go) and the pieces removed after a designer motion went to the trash (trashMotion). Its record tells them apart by
  // nothing, so the page tags the record of a 초기화 it keeps with `reset: true` (jobOf, on every poll too) and says 초기화
  // for it, 삭제 for the other.
  const jobOf = (job, reset) => (reset ? { ...job, reset: true } : job);
  const deleteWord = (job) => (job.reset ? "초기화" : "삭제");
  function jobLine(job = rigJob) {
    if (!job) return "";
    const head = { queued: "대기 중", running: job.action === "delete" ? `${deleteWord(job)} 중` : "생성 중", done: "완료",
                   failed: "실패" }[job.state] || job.state;
    return `${head} · ${job.done}/${job.total || "?"} · ${job.message}` +
      ((job.failures || []).length ? ` · 실패: ${job.failures.map((f) => f.item).join(", ")}` : "");
  }
  // the bar `id` as a job's (its text the job's line and what comes after it), or its own again
  function needBusy(id, after) {
    const box = $(id), busy = jobBusy();
    box.classList.toggle("busy", busy);
    if (!busy) return false;
    const job = rigJob;
    box.style.setProperty("--pct", (job.total ? Math.round((job.done / job.total) * 100) : 0) + "%");
    box.hidden = false;
    $(`${id}-text`).textContent = `${jobLine(job)}. ${after}`;
    return true;
  }
  function renderProgress(job) {
    if (job.state !== "queued" && job.state !== "running") return;  // (done: the tab is drawn again by pollJob)
    if (mode === "motion") needBusy("motion-need", "끝나면 모션이 나타납니다.");
    else if (mode === "acting") renderActingNeed();
    else if (mode === "rig") renderRigNeed();
    else if (mode === "chat") renderChatNeed();
  }

  async function pollJob(id, reset = false) {  // reset: the job is a 초기화 (jobOf)
    const started = performance.now();
    for (;;) {
      let job;
      try { job = await fetchJson(`api/jobs/${id}`); }
      catch (e) { toast("진행 상태를 받지 못했습니다: " + e.message); return; }
      rigJob = jobOf(job, reset);
      renderProgress(job);
      if (job.state === "done" || job.state === "failed") break;
      await new Promise((r) => setTimeout(r, 700));
    }
    try { await refreshManifest(); } catch { /* keep the old one */ }
    reportTiming(`job ${rigJob.action}`, performance.now() - started, { label: rigJob.label, state: rigJob.state });
    const verb = rigJob.action === "delete" ? deleteWord(rigJob) : "생성";
    // (the server says "삭제 완료 (파일 N개)" of both deletes: a 초기화 reads 초기화 완료 …)
    const said = rigJob.action === "delete" ? (rigJob.reset ? rigJob.message.replace(/^삭제/, "초기화") : rigJob.message)
                                            : `생성 ${rigJob.message}`;
    toast(rigJob.state === "done" ? `'${rigJob.label}' ${said}` : `${verb} 실패: ${rigJob.message}`);
    if (mode === "motion") renderMotion();
    if (mode === "acting") {
      actingStatus(""); actingNeed = "";
      const then = actingAfterJob && rigJob.action !== "delete" && rigJob.state === "done";
      if (actingAfterJob && !then) actingFailedKey = actingKeyNow();  // the items could not be made
      actingAfterJob = false;
      if (then) makeActing(); else renderActingNeed();  // the box's 모두 생성: the items made, now the acting
    }
    if (mode === "chat") { chatStatus(""); chatNeedMsg = ""; renderChatNeed(); chatPrepared = ""; prepareChat(); }
    if (mode === "rig") { rigEngineSel = ""; renderRig(); }  // the rig made again of what the job made
  }
