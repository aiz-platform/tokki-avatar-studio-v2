// Avatar Studio (asking the AI for a plan, 연출안: what the card of an item's and of the v1 maker's share: whether it can
// be asked, its choices, what it cost).
// One of the studio's scripts (catalog/viewer.html loads them in order): they share one scope, so what one
// declares at its top level the others use.
"use strict";

  const planClone = (x) => JSON.parse(JSON.stringify(x));
  const planSame = (a, b) => JSON.stringify(a) === JSON.stringify(b);
  // a choice as a box or a dot to tick (name: the radios' group, "" a checkbox), its name and line; tag: markup after
  // the name, extra: after the line (the card's own words, never the AI's)
  function planChoice({ act, data, on, label, about = "", name = "", tag = "", extra = "" }) {
    const type = name ? "radio" : "checkbox";
    return `<label class="${name ? "plan-rd" : "plan-ck"}${on ? " on" : ""}"><input type="${type}"${name ? ` name="${esc(name)}"` : ""} ` +
      `data-act="${act}" ${data}${on ? " checked" : ""}><span><b>${esc(label)}</b>${tag}` +
      `${about ? `<br>${esc(about)}` : ""}${extra}</span></label>`;
  }
  function createBlocked() {
    const s = aiSettings;
    if (!s) return "";  // (not known: the server says why, if it cannot)
    if (s.mode === "api" && !s.keySet) return "API 키가 없습니다. 「연결 설정」에서 넣어 주세요";
    if (s.mode === "claude-code" && !s.claudeFound) return "이 맥에서 claude(Claude Code)를 찾지 못했습니다. 「연결 설정」에서 API 키로 바꿔 주세요";
    return "";
  }
  function usageText(u, how) {
    if (!u) return "";
    const n = (v) => Number(v || 0).toLocaleString();
    return `입력 ${n(u.inputTokens)} · 출력 ${n(u.outputTokens)} 토큰` +
      (u.costUsd != null ? ` · 약 $${Number(u.costUsd).toFixed(3)}` : "") +
      (how === "claude-code" ? " (Claude Code: 구독 사용량이라 금액은 참고용)" : "");
  }
