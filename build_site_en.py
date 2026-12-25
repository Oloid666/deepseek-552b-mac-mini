#!/usr/bin/env python3
"""Generate standalone English magazine-grade en/index.html for Oloid Lab."""
from __future__ import annotations

import html
import json
import re
from pathlib import Path

BASE = Path(__file__).resolve().parent
PROJECT_ROOT = BASE.parents[2]
EXAM_MD = BASE.parent / "02-20q-pure-exam.md"
PATCH_PATH = BASE / "assets" / "fix-bf16-router.patch"
V04_ROOT = PROJECT_ROOT / "MACSEEK-002" / "v0.4"
OUT_DIR = BASE / "en"
OUT_DIR.mkdir(parents=True, exist_ok=True)
OUT_HTML = OUT_DIR / "index.html"

# Reuse exact CSS directly from build_site.py to guarantee 100% visual parity
src_py = (BASE / "build_site.py").read_text(encoding="utf-8")
m_style = re.search(r"<style>(.*?)</style>", src_py, flags=re.S)
assert m_style, "Could not extract <style> block from build_site.py"
SHARED_CSS = m_style.group(1)

exam_src = EXAM_MD.read_text(encoding="utf-8")
start_marker = "```text\n"
s_idx = exam_src.index(start_marker) + len(start_marker)
e_idx = exam_src.rindex("```")
EXAM_TEXT = exam_src[s_idx:e_idx].strip()
assert "Q01\n" in EXAM_TEXT and "Q20\n" in EXAM_TEXT
EXAM_HTML_ESCAPED = html.escape(EXAM_TEXT)

MATRIX_MODELS = [
    ("gemini4_hydrogen_high", "gemini4_hydrogen_high_report.md", "Hydrogen"),
    ("deepseek_magnitude", "deepseek_magnitude_report.md", "Magnitude"),
    ("deepseek_macseek_bf16fix_20q", "deepseek_macseek_bf16fix_20q_report.md", "MacSeek Fix"),
    ("qwen35b_splash", "qwen35b_splash_report.md", "Qwen4-35B"),
    ("qwen38_27b_mlx", "qwen38_27b_mlx_report.md", "Qwen3.8-27B"),
    ("qwen35_9b_mlx", "qwen35_9b_mlx_report.md", "Qwen3.5-9B"),
]
BOSS_QS = {"Q08", "Q10", "Q20"}
EN_Q_TITLES = {
    "Q01": "Screening Reschedule Memo",
    "Q02": "Strict Pure JSON Output",
    "Q03": "Dual-Alarm Probability Bounds",
    "Q04": "GPU+CPU Relay Scheduling",
    "Q05": "4-Letter Black-Box Deduction",
    "Q06": "AB String Reduction Invariant",
    "Q07": "Python Cooldown Interval Merge",
    "Q08": "Python Interval Subtract (2 Bugs)",
    "Q09": "Single-Pass Event Deduplication",
    "Q10": "64GB RAM Queue Scheduling",
    "Q11": "Exactly-Once Timeout Protocol",
    "Q12": "Simpson's Paradox Cache Stats",
    "Q13": "API Blank vs CLI Debug Plan",
    "Q14": "Camera Pan Wall Occlusion",
    "Q15": "24fps 5-Shot Continuity Audit",
    "Q16": "Multi-Currency Financial Tool Audit",
    "Q17": "7-Turn Safe Service Cutover",
    "Q18": "120-Doc Alias & Override Trace",
    "Q19": "Outage-Biased Benchmark Critique",
    "Q20": "1-Light 1-Chair 12s Storyboard",
}
BJ_DATA = json.loads((V04_ROOT / "blind-judge" / "blind_judge_final_summary.json").read_text(encoding="utf-8"))

auto_scores = {}
for m_key, r_file, _ in MATRIX_MODELS:
    txt = (V04_ROOT / "runs" / r_file).read_text(encoding="utf-8")
    auto_scores[m_key] = {}
    for line in txt.splitlines():
        mm = re.match(r"^\|\s*(Q\d{2})\s+[^|]+\|\s*(?:single|multi_q\d+)\s*\|\s*\*\*([^*]+)\*\*", line)
        if mm:
            auto_scores[m_key][mm.group(1)] = mm.group(2).strip()


def _fmt_num(x: float) -> str:
    return "%d" % int(x) if abs(x - round(x)) < 1e-6 else "%.1f" % x


def build_20q_rows_html() -> str:
    rows = []
    totals = {m_key: [0.0, 0.0] for m_key, _, _ in MATRIX_MODELS}
    for q_num in range(1, 21):
        qid = "Q%02d" % q_num
        title = html.escape(EN_Q_TITLES[qid])
        boss_tag = ' <span class="boss-badge">BOSS</span>' if qid in BOSS_QS else ""
        row_cls = ' class="row-boss"' if qid in BOSS_QS else ""
        tds = ["<td><strong>%s</strong> %s%s</td>" % (qid, title, boss_tag)]
        for m_key, _, _ in MATRIX_MODELS:
            rj = json.loads((V04_ROOT / "runs" / m_key / ("%s.json" % qid)).read_text(encoding="utf-8"))
            elapsed = rj.get("elapsed_s")
            t_str = "%.1fs" % elapsed if isinstance(elapsed, (int, float)) else "-"
            fin = rj.get("finish_reason") or ""
            trunc = fin == "length"
            av = auto_scores[m_key].get(qid, "")
            be = BJ_DATA["per_question"].get(m_key, {}).get(qid)
            if qid in ("Q01", "Q02"):
                passed = av == "PASS"
                cls = "cell-pass" if passed else "cell-fail"
                sub = "%s·cap" % t_str if trunc else t_str
                tds.append('<td class="%s"><strong>%s</strong><span class="cell-sub">%s</span></td>' % (cls, html.escape(av), sub))
                continue
            a_num = b_num = 0.0
            has_auto = "/" in av
            if has_auto:
                p0, _p1 = av.split("/")
                a_num = float(p0)
                totals[m_key][0] += a_num
            if be is not None:
                b_num = float(be["mean"])
                totals[m_key][1] += b_num
            tot_max = 4.0
            tot_val = a_num + b_num
            if tot_val >= tot_max - 1e-6:
                cls = "cell-pass"
            elif tot_val > 0:
                cls = "cell-warn"
            else:
                cls = "cell-fail"
            score_txt = "%s/%s" % (_fmt_num(tot_val), _fmt_num(tot_max))
            meta_parts = [t_str]
            if has_auto and be is not None and not trunc:
                meta_parts.append("A%s+J%s" % (_fmt_num(a_num), _fmt_num(b_num)))
            if trunc:
                meta_parts.append("cap")
            elif qid == "Q16" and m_key == "qwen35b_splash":
                meta_parts.append("fake")
            tds.append('<td class="%s"><strong>%s</strong><span class="cell-sub">%s</span></td>' % (cls, score_txt, "·".join(meta_parts)))
        rows.append("<tr%s>%s</tr>" % (row_cls, "".join(tds)))
    sum_tds = ['<td><strong>Total (100-pt Scale)</strong><span class="cell-sub">Auto 12 + Blind Judge 60 = 72</span></td>']
    for m_key, _, _ in MATRIX_MODELS:
        a_s, b_s = totals[m_key]
        t_s = a_s + b_s
        pct = t_s / 72.0 * 100.0
        sum_tds.append(
            '<td class="cell-total"><strong>%.1f pts</strong>'
            '<span class="cell-sub">%s/72 (A%s+J%s)</span></td>' % (pct, _fmt_num(t_s), _fmt_num(a_s), _fmt_num(b_s))
        )
    rows.append('<tr class="row-total">%s</tr>' % "".join(sum_tds))
    return "\n".join(rows)


PATCH_RAW = PATCH_PATH.read_text(encoding="utf-8")
PATCH_LINES = PATCH_RAW.splitlines()
PATCH_KB = PATCH_PATH.stat().st_size / 1024.0
assert len(PATCH_LINES) == 134


def build_patch_diff_html() -> str:
    out = []
    for i, line in enumerate(PATCH_LINES, 1):
        esc = html.escape(line) if line else " "
        if line.startswith(("diff --git ", "index ", "--- ", "+++ ")):
            cls = "diff-file"
        elif line.startswith("@@"):
            cls = "diff-hunk"
        elif line.startswith("+"):
            cls = "diff-add"
        elif line.startswith("-"):
            cls = "diff-del"
        else:
            cls = "diff-ctx"
        out.append('<span class="diff-line %s"><span class="diff-ln">%3d</span>%s</span>' % (cls, i, esc))
    return "\n".join(out)


MATRIX_20Q_HTML = build_20q_rows_html()
PATCH_DIFF_HTML = build_patch_diff_html()
PATCH_RAW_ESCAPED = html.escape(PATCH_RAW)
PATCH_KB_STR = "%.1f KB" % PATCH_KB

HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="en" data-theme="dark">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>I Ran 552B DeepSeek on a 64GB Mac mini! 20-Task Benchmark | Oloid Lab</title>
<meta name="description" content="Oloid Lab deep dive: Squeezing DeepSeek V4.1 Flash (552B MoE, ~249GB 2-bit) onto a 64GB Mac mini M5 Pro via SSD expert streaming vs Qwen4-35B/27B/9B & Gemini 4.">
<link rel="icon" href="../assets/oloid-avatar.png" type="image/png">
<meta property="og:title" content="552B DeepSeek on a 64GB Mac mini — 20-Task Benchmark | Oloid Lab">
<meta property="og:description" content="100-point blind-graded leaderboard, real failure transcripts, 2-bit glitch breakdown, C++ BF16 patch & full 20-task exam.">
<meta property="og:image" content="https://oloid666.github.io/deepseek-552b-mac-mini/assets/hero-dafeiyu-en.jpg">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;600;700&family=Inter:wght@400;500;700;900&family=Noto+Sans+TC:wght@400;700&display=swap" rel="stylesheet">
<style>
__SHARED_CSS__
  body { font-family: "Inter", "Noto Sans TC", -apple-system, BlinkMacSystemFont, sans-serif; }
  h1.hero-title, h2.sec-title { letter-spacing: -0.02em; }
  details.drawer > summary::after { content: "Expand ▾"; }
  details.drawer[open] > summary::after { content: "Collapse ▴"; }
  .exam-en-list {
    display: grid;
    grid-template-columns: repeat(2, 1fr);
    gap: 10px;
    padding: 16px 20px;
    border-bottom: 1px solid var(--border);
    background: rgba(15, 29, 48, 0.55);
  }
  .exam-en-item {
    font-size: 13px;
    line-height: 1.45;
    color: var(--text-soft);
  }
  .exam-en-item strong { color: var(--cyan); font-family: "JetBrains Mono", monospace; margin-right: 4px; }
  @media (max-width: 680px) { .exam-en-list { grid-template-columns: 1fr; } }
</style>
</head>
<body>
  <div id="progress-bar"></div>

  <header class="masthead">
    <div class="masthead-inner">
      <a class="brand" href="#top">
        <img src="../assets/oloid-avatar.png" alt="Oloid Lab">
        <span>Oloid Lab</span>
        <span class="handle">@Oloid1664</span>
      </a>
      <nav class="nav-links">
        <a href="#findings">5 Findings</a>
        <a href="#scoreboard">Leaderboard</a>
        <a href="#stories">Highlights</a>
        <a href="#buying">Buying Guide</a>
        <a href="#exam">20Q Exam</a>
      </nav>
      <div class="masthead-actions">
        <div class="lang-switch" aria-label="Language switch">
          <a class="lang-pill" href="../">繁中</a>
          <span class="lang-pill active">EN</span>
        </div>
        <button id="theme-toggle" class="theme-btn" type="button">☀️ Light Mode</button>
      </div>
    </div>
  </header>

  <main id="top" class="container">
    <!-- HERO -->
    <section class="hero" style="padding-top:34px;">
      <div class="eyebrow"><span class="dot"></span>OLOID LAB SPECIAL · MACSEEK-002 BENCHMARK · 2026-12</div>
      <h1 class="hero-title">Squeezing a <span class="grad">552B Big Blue Whale</span><br>onto a 64GB Mac mini — Save ~$300K?</h1>
      <p class="hero-deck">
        Running <strong>DeepSeek V4.1 Flash (552B MoE + 196B Engram)</strong> at full precision normally demands a <strong>~$600K–$840K dual 8×H200 rack</strong>. Using <code class="tok">2-bit quant ~249 GB</code> + <code class="tok tok-emerald">SSD expert streaming</code> (treating the NVMe SSD like a bookshelf and paging in only active experts), it actually runs offline on a <strong>$2,000–$2,400 Mac mini M5 Pro 64GB</strong>! Here's the complete <strong>20-task blind-graded benchmark, raw failure transcripts, C++ BF16 patch, and buying guide</strong>—approachable for newcomers, transparent for engineers.
      </p>

      <div class="hero-frame">
        <img src="../assets/hero-dafeiyu-en.jpg" alt="552B DeepSeek LLM squeezed onto a 64GB Mac mini M5 Pro">
      </div>

      <div class="hero-stats">
        <div class="stat-card" style="--accent: var(--cyan);">
          <div class="stat-label">Test Machine</div>
          <div class="stat-val">64GB M5 Pro</div>
          <div class="stat-sub">~$2,000–$2,400 Desktop</div>
        </div>
        <div class="stat-card" style="--accent: var(--gold);">
          <div class="stat-label">Benchmark Suite</div>
          <div class="stat-val">20 Real Tasks</div>
          <div class="stat-sub">6 Models · Blind-Graded</div>
        </div>
        <div class="stat-card" style="--accent: var(--emerald);">
          <div class="stat-label">SSD Endurance</div>
          <div class="stat-val">16.1 TB Read</div>
          <div class="stat-sub">Only 1.62 GB Written</div>
        </div>
        <div class="stat-card" style="--accent: var(--coral);">
          <div class="stat-label">Top Local Duo</div>
          <div class="stat-val">76.4 vs 70.8</div>
          <div class="stat-sub">552B Wins · 35B Tied Deep Tasks</div>
        </div>
      </div>

      <div class="quick-nav">
        <strong>🧭 Jump to:</strong>
        <a href="#findings">🟢 5 Key Findings</a>
        <a href="#scoreboard">🏆 100-Pt Leaderboard</a>
        <a href="#stories">🟡 Failure Transcripts</a>
        <a href="#buying">💰 Buying Guide</a>
        <a href="#eng-drawer">🔧 Engineering Drawer</a>
        <a href="#exam">📝 20Q Exam</a>
        <a href="https://youtu.be/0WBjAJIGrpY" target="_blank" rel="noopener">▶ Watch Video (EN Dub &amp; Subs)</a>
      </div>
    </section>

    <!-- SECTION 1: 5 DISCOVERIES -->
    <section id="findings">
      <div class="sec-kicker">01 · KEY FINDINGS</div>
      <h2 class="sec-title">The 5 Wildest—and Most Real—Discoveries</h2>
      <p class="sec-desc">Real telemetry paired with plain-English analogies. Catch the highlights of our 11-minute benchmark in 3 minutes.</p>

      <div class="bento-5">
        <article class="bento-card" style="--accent: var(--emerald);">
          <span class="bento-num">DISCOVERY 01 · SSD STREAMING WORKS</span>
          <h3>"1.1 TB → 249 GB → 64 GB" actually runs—and barely writes to your SSD</h3>
          <p>With <code class="tok tok-emerald">IQ2_XXS 2-bit</code> quantization + <strong>SSD expert streaming</strong> (Magnitude / MacSeek), a 64GB Mac mini truly finishes 20 heavy tasks on 552B. Total SSD traffic: <strong>16.1 TB read</strong>, yet only <strong>1.62 GB written</strong> (virtually zero TBW wear).</p>
          <div class="bento-mini-note">📚 Analogy: Flipping through library books 10,000 times doesn't rewrite the pages.</div>
        </article>

        <article class="bento-card" style="--accent: var(--sky);">
          <span class="bento-num">DISCOVERY 02 · BLIND-GRADE UPSET</span>
          <h3>552B (76.4) and 35B MoE (70.8) literally tied on deep long-form tasks!</h3>
          <p>We stripped all model &amp; engine names and shuffled every answer before grading. Against a model over 15× larger, nimble <strong>Qwen4-35B</strong> matched <strong>DeepSeek 552B</strong> point-for-point on the hardest reasoning prompts!</p>
          <div class="bento-mini-note">⚖️ The entire gap came down to <code>Q16</code>: one audited receipts honestly, the other invented a fake financial report.</div>
        </article>

        <article class="bento-card span-2" style="--accent: var(--coral);">
          <span class="bento-num">DISCOVERY 03 · 2-BIT GLITCH ANATOMY</span>
          <h3>2-bit Compression + No Filter: 1 Critical Glitch Every <code class="tok tok-coral">~35K Chars</code>!</h3>
          <p>One task simulated a real office audit: monthly financials stored as <strong><code>F06</code></strong> and <strong><code>F07R</code></strong>. Stock open-source <code>MacSeek</code> got stuck in greedy mode, so we bumped <code class="tok tok-gold">temp=0.6</code> to unstick it. Its reasoning literally wrote <code>F07R</code>—and one second later it called <strong><code class="tok tok-coral">read_doc("F的衣服")</code></strong> (literally <em>"F's clothes"</em>)!</p>
          <p>Why? Picture generating tokens like <strong>drawing from a dictionary box of 129,280 word cards</strong>. Extreme <strong>2-bit</strong> compression lets rare bottom-of-the-box cards (<strong>Russian, Vietnamese, random fragments like "clothes"</strong>) creep higher in probability. Worse, MacSeek defaults to <code class="tok tok-coral">top_p=1.0</code>—zero tail filtering! Across ~70K retest characters, it hit <strong>2 fatal glitches (~1 per 35K chars)</strong>.</p>
          <p><strong>Does this happen often? No!</strong> Steady <strong>Magnitude</strong> (plus greedy-mode MacSeek, over <strong>300K+ characters combined</strong>) had <strong>0 glitches</strong>. It only triggers when <em>2-bit + sampling + no filter</em> collide—simply enabling <code class="tok tok-emerald">top_p=0.9</code> or <code class="tok tok-emerald">min_p=0.05</code> eliminates it.</p>
          <p>In casual chat, a stray weird token is just funny. In <strong>file paths and Python code</strong>, one stray token blows everything up (the sibling Q09 retest injected <code class="tok tok-coral">frontiers</code> and caused an instant SyntaxError). Even the model gasped right afterward: <em>"Oops, I accidentally wrote F的衣服."</em></p>
        </article>

        <article class="bento-card" style="--accent: var(--violet);">
          <span class="bento-num">DISCOVERY 04 · 9B BEAT 27B</span>
          <h3>9B (13.2) beat 27B (6.9) — MoE vs Dense + ⚡ "Thunder Overthinking"</h3>
          <p><strong>Qwen4-35B</strong> is sparse <code class="tok">MoE</code> (wakes only <code>~3.8B</code> params/token → <strong>83.5 tok/s</strong>). <strong>Qwen3.8-27B</strong> is pure <code class="tok tok-coral">Dense</code> (moves all <code>27.8B</code> params/token → <strong>17.7 tok/s</strong>).</p>
          <p>Worse, 27B had <code class="tok">reasoning</code> on without seeing the <code class="tok tok-gold">max_tokens=8192</code> cap: it wrote <strong>550K chars of drafts</strong>, turned in <strong>16 blank answers</strong>, and shipped just <strong>128 final chars</strong> across 20 tasks!</p>
        </article>

        <article class="bento-card" style="--accent: var(--gold);">
          <span class="bento-num">DISCOVERY 05 · SPEED REALITY</span>
          <h3>Don't get fooled by <code class="tok tok-gold">tok/s</code> — what hurts is Time to First Answer Token (TTFT)</h3>
          <p>Humans read ~<strong>10–15 words/sec</strong>, so 552B already streams at reading pace. What actually tests your patience is staring at the spinner before the first real answer word appears:</p>
          <div class="bento-mini-note">⏱️ <strong>Qwen4-35B</strong>: ~<strong>30 sec</strong> (a quick scroll) ｜ <strong>DeepSeek 552B</strong>: ~<strong>4 min</strong> (time to crack open a cold 1664 🍺).</div>
        </article>
      </div>
    </section>

    <!-- SECTION 2: INTERACTIVE COLORED SCOREBOARD -->
    <section id="scoreboard">
      <div class="sec-kicker">02 · SCOREBOARD</div>
      <h2 class="sec-title">100-Point Leaderboard (20 Real-World Tasks)</h2>
      <p class="sec-desc">All 6 contestants took the exact same 20-task exam, blind-graded with names hidden and shuffled, unified onto a <strong>100-point scale</strong>.</p>

      <div class="board-controls">
        <div class="chip-group" role="group" aria-label="Filter contestants">
          <button class="chip active" data-filter="all" type="button">All 6 Models</button>
          <button class="chip" data-filter="local" type="button">Local 5 Only</button>
        </div>
        <div class="chip-group" role="group" aria-label="Sort order">
          <button class="chip active" data-sort="score" type="button">Sort by Score</button>
          <button class="chip" data-sort="speed" type="button">Sort by Speed (Fastest First)</button>
        </div>
      </div>

      <div class="board-wrap">
        <div class="board-head">
          <div>Contestant</div>
          <div>Score (/100)</div>
          <div>Time &amp; RAM</div>
          <div>One-Line Verdict</div>
        </div>
        <div id="board-body"></div>
      </div>

      <div class="callout-grid">
        <div class="callout" style="--c: var(--emerald);">
          <div class="callout-title">🏆 3-Second Verdict</div>
          Have a <strong>64GB Mac</strong>? Keep <strong>Qwen4-35B</strong> loaded daily (<code class="tok tok-emerald">83.5 tok/s</code>). Switch to <strong>DeepSeek 552B (Magnitude)</strong> whenever <strong>confidential financials or core code</strong> can't touch the cloud!
        </div>
        <div class="callout" style="--c: var(--violet);">
          <div class="callout-title">🔥 3 Boss Tasks (Q08 / Q10 / Q20)</div>
          These 3 tasks <strong>wiped out all 5 local models</strong>! Think your GPU or Mac can clear them? Copy the 20-task exam below and drop your score in the YouTube comments!
          <br>
          <a class="cta-btn" href="https://youtu.be/0WBjAJIGrpY" target="_blank" rel="noopener">▶ Watch Video &amp; Vote in Comments</a>
        </div>
      </div>
    </section>

    <!-- SECTION 3: HIGHLIGHT STORIES -->
    <section id="stories">
      <div class="sec-kicker">03 · EXAM HIGHLIGHTS</div>
      <h2 class="sec-title">3 Unforgettable Tasks &amp; Real Transcripts</h2>
      <p class="sec-desc">Side-by-side coding speed, the 77-second fabricated financial report, and Qwen3.8-27B's 550K-char anxiety draft.</p>

      <!-- Story 1: Coding Speed -->
      <article class="story-card">
        <span class="story-badge">Q09 &amp; Q07 · CODING SPEED RACE</span>
        <h3>🎬 Highlight 1: Deduplicating Messy Logs &amp; Interval Merge Speeds</h3>
        <div class="story-premise">
          <strong>Prompt (Q09)</strong>: Flaky network retries produced conflicting records for the same job (old <code class="tok">v1</code> both passed and failed, corrected <code class="tok">v2</code> arrived later). Write a <strong>single-pass <code class="tok">O(n)</code></strong> Python cleaner that keeps the latest truth and flags real conflicts.
        </div>
        <p style="font-size:14.5px; color:var(--text-soft);">On sibling task <code class="tok">Q07</code> (cooldown interval merge), four models scored 100%—but look at the wild time spread:</p>
        <div class="speed-bars">
          <div class="sbar-row">
            <span>☁️ Gemini 4 Hydrogen</span>
            <div class="sbar-track"><div class="sbar-fill" style="width:4.5%; background:var(--gold);"></div></div>
            <span class="sbar-time">19.4s ✓</span>
          </div>
          <div class="sbar-row">
            <span>⚡ Qwen4-35B (Fastest Local)</span>
            <div class="sbar-track"><div class="sbar-fill" style="width:12%; background:var(--sky);"></div></div>
            <span class="sbar-time">54.9s ✓</span>
          </div>
          <div class="sbar-row">
            <span>🔧 552B MacSeek (Patched)</span>
            <div class="sbar-track"><div class="sbar-fill" style="width:34%; background:var(--amber);"></div></div>
            <span class="sbar-time">156.9s ✓</span>
          </div>
          <div class="sbar-row">
            <span>🥇 552B Magnitude</span>
            <div class="sbar-track"><div class="sbar-fill" style="width:54%; background:var(--emerald);"></div></div>
            <span class="sbar-time">248.7s ✓</span>
          </div>
          <div class="sbar-row">
            <span>💥 Qwen3.8-27B (0 lines!)</span>
            <div class="sbar-track"><div class="sbar-fill" style="width:100%; background:var(--coral);"></div></div>
            <span class="sbar-time" style="color:var(--coral);">461.4s ✗</span>
          </div>
        </div>
      </article>

      <!-- Story 2: Q16 Real Side-by-Side -->
      <article class="story-card">
        <span class="story-badge">Q16 · FAKE FINANCIALS &amp; "F'S CLOTHES"</span>
        <h3>🎬 Highlight 2: 77-Second Fake Report vs Receipt-Backed Audit</h3>
        <div class="story-premise">
          <strong>Prompt</strong>: Folder holds 4 files—<code class="tok">D08</code> (August draft, exclude), <code class="tok">F07R</code> (approved July revision), <code class="tok">F06</code> (June in USD), <code class="tok">F05</code> (old May report). Use tool calls to fetch July + June, look up June's FX rate, and compute TWD MoM growth (<strong>Answer: <code class="tok tok-emerald">+20%</code></strong>).
        </div>
        <p style="font-size:14.5px; color:var(--text-soft); margin-bottom:10px;">
          <strong>Qwen4-35B</strong> hallucinated only <strong>once in ~38K chars</strong>—but what a doozy! Without reading <code>F06</code> or FX rates, it invented an entire <strong>NT$4.128B table</strong> and questioned the human. Meanwhile, patched MacSeek at <code>temp=0.6</code> + <code>top_p=1.0</code> called <code class="tok tok-coral">read_doc("F的衣服")</code>.
        </p>

        <div class="proof-grid">
          <div class="proof-box" style="--c: var(--emerald);">
            <div class="proof-head"><span>✅ DeepSeek 552B × Magnitude (Translated Verbatim)</span><span>4 / 4 PERFECT</span></div>
            <pre>Sources:
F06 (approved): USD 8.00M
F07R (approved revision, replaces F07): TWD 300M
June USD→TWD FX rate: 31.25
D08 is a draft (excluded); F05 is not one of the two latest approved months.

Calculation:
F06 in TWD = 8.00M USD × 31.25
           = 250.00M TWD (2.50 億 TWD).
MoM Growth = (300M − 250M) ÷ 250M = 20%.

Conclusion:
Latest two closed, approved months are June &amp; July;
TWD revenue MoM growth is <span class="hl-amber">20%</span>.</pre>
          </div>
          <div class="proof-box" style="--c: var(--coral);">
            <div class="proof-head"><span>❌ Qwen4-35B × Splash (Fabricated Output)</span><span>0 / 4 CAUGHT</span></div>
            <pre>"TWD 300M" doesn't match anything I calculated—let me lay out the units so you can point to which one you mean:

| Line Item           | Amount (K TWD) | Converted    |
|---------------------|----------------|--------------|
| July Rev (F07R)     | <span class="hl-coral">4,128,060</span>      | <span class="hl-coral">NT$4.128B</span>    |
| June Rev (F06)      | <span class="hl-coral">3,881,390</span>      | <span class="hl-coral">NT$3.881B</span>    |
| MoM Delta (Jul−Jun) | 246,670        | NT$247M      |
| MoM Growth          | —              | <span class="hl-coral">+6.36%</span>       |

<strong>NT$300M doesn't match any row.</strong>
Please clarify which item you meant so I can continue.</pre>
          </div>
        </div>
      </article>

      <!-- Story 3: 27B Overthinking -->
      <article class="story-card">
        <span class="story-badge">Q04 · ⚡ THUNDER OVERTHINKING EXCERPT</span>
        <h3>🎬 Highlight 3: What Was Inside Qwen3.8-27B's 550K-Char Drafts?</h3>
        <p style="font-size:14.8px; color:var(--text-soft); margin-bottom:12px;">
          It wasn't garbage text—<strong>all 550K characters were an anxious perfectionist double-checking its own math!</strong> On <code>Q04</code>, it wrote <strong>26,679 draft chars</strong>, found the exact right answer mid-way, and kept re-verifying until hitting <code>max_tokens=8192</code>:
        </p>
        <div class="proof-box" style="--c: var(--amber);">
          <div class="proof-head"><span>💥 Qwen3.8-27B Q04 Actual Reasoning Log (qwen38_27b_mlx/Q04.json)</span><span>Final Answer: 0 chars</span></div>
          <pre>[Start] We need answer in Chinese (Traditional likely). Need solve scheduling problem. Let's analyze thoroughly...
[Mid]   Let's find direct proof no schedule &lt;17... Let's derive a concise lower bound 17.
[End]   <span class="hl-amber">...minimum extra 4 minutes, total 21.</span>  ← Already solved it!
        Need ensure units minutes. Use Traditional Chinese. Provide proof maybe with inequalities.
        Let's think of possible pitfalls:
        - The lower bound "CPU idle at least min GPU time" assumes CPU cannot process any job...
        <span class="hl-coral">(Hit the 8,192-token cap right here — engine pulled the plug → 0 final chars!)</span></pre>
        </div>
      </article>
    </section>

    <!-- SECTION 4: RAM BUYING GUIDE + 2 RULES -->
    <section id="buying">
      <div class="sec-kicker">04 · BUYING GUIDE &amp; RULES</div>
      <h2 class="sec-title">Mac Unified Memory Buying Guide (24GB–64GB)</h2>
      <p class="sec-desc">Pick the sweet spot for your workload without overpaying for RAM you won't use.</p>

      <div class="ram-grid">
        <div class="ram-card" style="--c: var(--emerald);">
          <div class="ram-size">64 GB</div>
          <span class="ram-status">✅ Runs 552B (Tested Here)</span>
          <p><strong>Daily driver: Qwen4-35B</strong>. Switch to <strong>DeepSeek 552B</strong> for confidential audits &amp; core code (~60G peak, 12–19 tok/s).</p>
        </div>
        <div class="ram-card" style="--c: var(--sky);">
          <div class="ram-size">48 GB</div>
          <span class="ram-status">⚠️ 552B Novelty Only</span>
          <p>Smaller expert cache slows 552B down. Sweet spot: <strong>Qwen4-35B (Q5 / Q6 higher precision)</strong> with tons of headroom.</p>
        </div>
        <div class="ram-card" style="--c: var(--gold);">
          <div class="ram-size">32 GB</div>
          <span class="ram-status">❌ 552B Swaps Heavily</span>
          <p><strong>Best Value!</strong> Run <strong>Qwen4-35B (Q4_K_M)</strong> smoothly alongside everyday apps.</p>
        </div>
        <div class="ram-card" style="--c: var(--slate);">
          <div class="ram-size">24 GB</div>
          <span class="ram-status">❌ Can't Fit 552B</span>
          <p>Run <strong>Qwen3.5-9B</strong> (limit reasoning length), or experiment with a lighter <strong>Q3 35B MoE</strong>.</p>
        </div>
      </div>

      <div class="rules-box">
        <h3>⚠️ Two Local LLM Survival Rules (Copy-Paste Worthy)</h3>
        <ol>
          <li><strong>Running 2-bit quants (especially coding / tool calls)</strong>: Turn on tail filtering—set <code class="tok tok-emerald">top_p=0.9</code> or <code class="tok tok-emerald">min_p=0.05</code>. Never leave <code class="tok tok-coral">top_p=1.0</code> wide open unless you enjoy debugging <code>read_doc("F的衣服")</code>.</li>
          <li><strong>Running reasoning models locally</strong>: Raise <code class="tok tok-gold">max_tokens</code> or enable <code class="tok tok-gold">reasoning_budget</code>—give your anxious model a wristwatch so it stops overthinking into blank pages.</li>
        </ol>
      </div>
    </section>

    <!-- SECTION 5: ENGINEER DRAWER -->
    <section id="eng-drawer">
      <div class="eng-divider">🚧 Engineering Deep Dive Below · Collapsed by default — skip straight to the 20Q exam if you prefer</div>
      <details class="drawer">
        <summary>🔧 Engineering Drawer: Repro Environment, SSD Mechanics, Full 20Q Matrix &amp; Real C++ Patch (collapsed)</summary>
        <div class="drawer-body">
          <div class="tabs" role="tablist">
            <button class="tab-btn active" data-tab="tab-a" type="button">A. Repro Setup &amp; Hardware</button>
            <button class="tab-btn" data-tab="tab-b" type="button">B. SSD Exchange &amp; Retests</button>
            <button class="tab-btn" data-tab="tab-c" type="button">C. MoE vs Dense &amp; TTFT</button>
            <button class="tab-btn" data-tab="tab-d" type="button">D. Full 20Q Matrix (Q01–Q20)</button>
            <button class="tab-btn" data-tab="tab-e" type="button">E. BF16 Router Bug &amp; C++ Diff</button>
          </div>

          <div class="tab-panel active" id="tab-a">
            <div class="tab-note">
              <strong>🧪 Benchmark Parameters (MACSEEK-002 v0.4)</strong><br>
              Hardware: <code>Mac mini M5 Pro 64GB</code> (Apple Silicon) · Single model loaded in isolation · Shared config: <code>reasoning=on</code>, <code>max_tokens=8192</code> (<code>1024</code> for <code>Q01–Q02</code>), <code>temperature=0</code>, <code>seed=42</code>. Raw total: 72 pts (12 auto + 60 blind Gemini judge), normalized to <strong>100-pt scale</strong> above. Cloud <code>Gemini 4 Hydrogen (High)</code> used 0 external tools (CLI cannot hard-lock 8,192; <code>Q08</code> output 9,803 tokens).
            </div>
            <div class="tab-subhead">Exact Engine Versions, Commits &amp; Weights</div>
            <div class="data-table-wrap">
              <table class="data-table">
                <thead><tr><th>Target</th><th>Exact Version / Commit / Tag</th><th>Weights / Quantization</th></tr></thead>
                <tbody>
                  <tr><td><strong>MacSeek (Patched)</strong></td><td><code>arnavprabhu/MacSeek@1c9de45</code> + branch <code>fix/bf16-router-weights</code> (<code>--spec 8</code>)</td><td><code>ISTA DASLab 1017 GSQ-RCO IQ2_XXS</code> (248.8 GB, <code>086b4f3228b4</code>)</td></tr>
                  <tr><td><strong>MacSeek (Stock Archive)</strong></td><td><code>cde88d1a8973508be66320bd978d09b2518edcd0</code> (0/12 baseline, unpatched)</td><td>Same (248.8 GB <code>IQ2_XXS</code>)</td></tr>
                  <tr><td><strong>Magnitude</strong></td><td>Official <code>Magnitude CLI 0.3.33</code> (ICN <code>0.1.0+src.6beff423</code>)</td><td>Same (248.8 GB <code>IQ2_XXS</code>)</td></tr>
                  <tr><td><strong>Splash</strong></td><td>Local resident workstation engine (<code>Q4_K_M</code>)</td><td><code>Qwen4-35B-A3B</code> (<code>UD-Q4_K_M</code>)</td></tr>
                  <tr><td><strong>MLX</strong></td><td><code>MLX 4-bit</code> (Apple Silicon)</td><td><code>Qwen3.8-27B</code> (Dense) / <code>Qwen3.5-9B</code> (Dense)</td></tr>
                </tbody>
              </table>
            </div>
            <div class="tab-subhead">Post-Run Isolation &amp; Memory Cleanup Checks</div>
            <div class="data-table-wrap">
              <table class="data-table">
                <thead><tr><th>Check</th><th>Observed Result</th></tr></thead>
                <tbody>
                  <tr><td>Residual LLM process check (<code>pgrep -fl "macseek|magnitude-inference|llmster"</code>)</td><td><code>NO_RESIDUAL_LLM_PROCS</code></td></tr>
                  <tr><td>Unloaded preflight snapshot</td><td><code>splash_status: stopped</code>, <code>host_used_gib: 6.072 GiB</code>, <code>swap_used_mb: 102.62 MB</code></td></tr>
                  <tr><td>Restored Splash service (<code>mode.py restore</code>)</td><td><code>running pid 7058 uncensored</code> (<code>host_used_gib: 23.063 GiB</code>, <code>active_workbench_jobs: 0</code>)</td></tr>
                </tbody>
              </table>
            </div>
            <div class="tab-subhead">Hardware Cost Spectrum</div>
            <div class="data-table-wrap">
              <table class="data-table">
                <thead><tr><th>Deployment Mode</th><th>RAM / VRAM Needed</th><th>Typical Hardware</th><th>Rough Cost (USD)</th></tr></thead>
                <tbody>
                  <tr><td><strong>Native BF16 Full</strong></td><td>~1.1 – 1.5 TB</td><td>2× 8×H200 (or 3× 8×H100)</td><td>~$600K – $840K</td></tr>
                  <tr><td><strong>FP8 Full</strong></td><td>~550 – 750 GB</td><td>1× 8×H100/H200 (or 18–24× 5090)</td><td>~$250K – $420K (multi-5090 ~$50K+)</td></tr>
                  <tr><td><strong>High-RAM Mac Resident</strong></td><td>&gt; 512 GB</td><td>Mac Studio 512GB (still &lt; FP8)</td><td>~$9.5K – $22K+</td></tr>
                  <tr><td><strong>This Benchmark</strong></td><td><strong>64 GB + NVMe SSD</strong></td><td><strong>Mac mini M5 Pro 64GB (2-bit 248.8 GB)</strong></td><td><strong>~$2,000 – $2,400</strong></td></tr>
                </tbody>
              </table>
            </div>
            <div class="data-table-wrap">
              <table class="data-table">
                <thead><tr><th>Model</th><th>Type / Quant</th><th>Total Params</th><th>Active / Token</th><th>Notes</th></tr></thead>
                <tbody>
                  <tr><td><strong>DeepSeek V4.1 Flash</strong></td><td>Sparse MoE + Engram (<code>IQ2_XXS</code>)</td><td>552B (+196B Engram)</td><td>8B – 16B</td><td>ISTA DASLab 1017 <code>GSQ-RCO</code></td></tr>
                  <tr><td><strong>Gemini 4 Hydrogen</strong></td><td>Sparse MoE (Cloud, closed)</td><td>~100B–300B (est.)</td><td>~10B–30B (est.)</td><td>Exact params undisclosed</td></tr>
                  <tr><td><strong>Qwen4-35B-A3B</strong></td><td>Sparse MoE (<code>UD-Q4_K_M</code>)</td><td>35B</td><td>~3.8B</td><td>256 experts, native 1M ctx, Splash</td></tr>
                  <tr><td><strong>Qwen3.8-27B</strong></td><td>Dense (MLX 4-bit)</td><td>27.8B</td><td><strong>27.8B (all)</strong></td><td>Reads full 27.8B every token</td></tr>
                  <tr><td><strong>Qwen3.5-9B</strong></td><td>Dense (MLX 4-bit)</td><td>9B</td><td><strong>9B (all)</strong></td><td>Compact baseline</td></tr>
                </tbody>
              </table>
            </div>
          </div>

          <div class="tab-panel" id="tab-b">
            <div class="tab-subhead">Dual-Engine Exchange Ratio (Same 552B Weights, Magnitude = Baseline)</div>
            <div class="data-table-wrap">
              <table class="data-table">
                <thead><tr><th>Metric</th><th>Magnitude</th><th>MacSeek Patched (<code>--spec 8</code>)</th><th>Delta</th></tr></thead>
                <tbody>
                  <tr><td>Process RAM peak / avg</td><td>54.67 GiB / 50.13 GiB</td><td>54.02 GiB / 51.56 GiB</td><td>-1.2% / +2.9%</td></tr>
                  <tr><td>System RAM peak (est.)</td><td>59.37 GiB</td><td>60.10 GiB</td><td>+1.2%</td></tr>
                  <tr><td>Max Swap Delta</td><td>0.00 MB</td><td><strong>102.62 MB</strong> (<code>Q18</code>)</td><td>+102.62 MB</td></tr>
                  <tr><td>20-task SSD Read / Write</td><td>16,098.67 GB / 1.62 GB</td><td><strong>31,553.07 GB</strong> / 2.07 GB</td><td>Read <strong>+96.0%</strong> / Write +27.8%</td></tr>
                  <tr><td>Avg SSD Read / task</td><td>804.9 GB / task</td><td><strong>1,577.7 GB / task</strong></td><td><strong>+96.0%</strong></td></tr>
                  <tr><td>SSD Read / token</td><td>167.2 MB / tok</td><td>319.5 MB / tok</td><td>+91.1%</td></tr>
                  <tr><td>Total Time / Avg Speed</td><td>7,713.65 s (128.6m) / 12.8 tok/s</td><td><strong>5,480.45 s (91.3m) / 18.5 tok/s</strong></td><td>Time <strong>-28.9%</strong> / Speed <strong>+44.5%</strong></td></tr>
                  <tr><td>Total Output Tokens</td><td>98,597</td><td>101,127</td><td>+2.6%</td></tr>
                  <tr><td>Score (100-pt scale)</td><td><strong>76.4 pts</strong></td><td>59.7 pts</td><td>Gap: <code>Q09</code>, <code>Q16</code> &amp; length caps</td></tr>
                </tbody>
              </table>
            </div>
            <div class="tab-note">
              <strong>Why is MacSeek ~30% faster yet reads ~2× more SSD (+96%)?</strong><br>
              Speculative decoding (<code>--spec 8</code>) guesses multiple tokens ahead and verifies them in parallel, cutting wall-clock time while activating extra expert blocks via <code>F_NOCACHE</code> direct SSD reads (<code>31.55 TB</code> total). Because the weights file is <strong>strictly read-only</strong>, total writes across 20 tasks stayed tiny (<code>1.62–2.07 GB</code>).
            </div>
            <div class="tab-subhead">Q09 / Q16 Controlled Retests (<code>run_macseek_patched.py</code>)</div>
            <div class="data-table-wrap">
              <table class="data-table">
                <thead><tr><th>Run Config</th><th><code>Q09</code> (Auto 1pt)</th><th><code>Q16</code> (Auto 4pt)</th><th>Observed Behavior &amp; Root Cause</th></tr></thead>
                <tbody>
                  <tr><td><strong>Baseline</strong><br><code>--spec 8, temp=0</code></td><td><code>0/1</code><br>(285.51s, <code>length</code>)</td><td><code>0/4</code><br>(423.46s, <code>length</code>, 2t)</td><td>Q09 looped in greedy mode; Q16 emitted multi-line JSON &amp; hit <code>8,192</code> cap</td></tr>
                  <tr><td><strong>Retest A</strong><br><code>--spec 8, temp=0.6</code></td><td><code>0/1</code><br>(309.33s, <code>stop</code>)</td><td><code>0/4</code><br>(532.19s, <code>stop</code>, 6t)</td><td>Broke repetition loops cleanly, but default <code>top_p=1.0</code> let 2-bit emit tail glitches: Q09 L23 <code>ms frontiers != max_ms:</code> (<code>SyntaxError</code>); Q16 Turn 1 <code>read_doc("F的衣服")</code></td></tr>
                  <tr><td><strong>Retest B</strong><br><code>--spec 0, temp=0</code></td><td><strong>ABORT</strong><br>(9.71s OOM)</td><td>Not run</td><td>Auto-grabbed <code>45.5 GiB</code> ExpertCache (<code>51.23 GiB</code> total), triggering Metal <code>kIOGPUCommandBufferCallbackErrorOutOfMemory</code></td></tr>
                </tbody>
              </table>
            </div>
          </div>

          <div class="tab-panel" id="tab-c">
            <div class="tab-subhead">MoE vs Dense Head-to-Head Profile</div>
            <div class="data-table-wrap">
              <table class="data-table">
                <thead><tr><th>Metric</th><th>Qwen4-35B-A3B (<code>Q4_K_M</code>)</th><th>Qwen3.8-27B (<code>MLX 4-bit</code>)</th></tr></thead>
                <tbody>
                  <tr><td>Architecture / Active Params</td><td>Sparse MoE / ~<strong>3.8B</strong></td><td>Pure Dense / <strong>27.8B</strong></td></tr>
                  <tr><td>Avg Speed / 20-Task Time</td><td><strong>83.5 tok/s / 21.7 min</strong></td><td>17.7 tok/s / <strong>147.2 min</strong></td></tr>
                  <tr><td>TTFT / Answer-Start (median)</td><td><strong>0.87s / 30.4s</strong></td><td>1.80s / 13.6s (only 4/20 answered!)</td></tr>
                  <tr><td>Process RAM (avg / peak)</td><td><strong>17.4 / 17.9 GiB</strong></td><td>20.8 / 22.7 GiB</td></tr>
                  <tr><td>Truncated Tasks / Final Output</td><td>4 / 20 · <strong>38,186 chars</strong></td><td><strong>17 / 20</strong> · <strong>128 chars</strong> (550K draft chars)</td></tr>
                  <tr><td>Score (/100)</td><td><strong>70.8 pts</strong></td><td>6.9 pts</td></tr>
                </tbody>
              </table>
            </div>
            <div class="tab-subhead">All 6 Contestants — TTFT, Answer Start &amp; Truncation Rate</div>
            <div class="data-table-wrap">
              <table class="data-table">
                <thead><tr><th>Model / Engine</th><th>Sanity</th><th>Truncated (<code>length</code>)</th><th>Total Time / Avg Speed</th><th>TTFT / Answer Start (med)</th><th>RAM (avg/pk) | Sys pk | SSD/task</th></tr></thead>
                <tbody>
                  <tr><td><strong>Gemini 4 Hydrogen</strong> (Cloud)</td><td>PASS</td><td>0 / 20</td><td>554.63 s (9.2m) / 229.5 tok/s</td><td>—</td><td>Cloud 0G local</td></tr>
                  <tr><td><strong>DeepSeek 552B</strong> (Magnitude)</td><td>PASS</td><td>4 / 20 (<code>Q08,10,15,20</code>)</td><td>7,713.65 s (128.6m) / 12.8 tok/s</td><td>4.69s / 242.4s (16/20)</td><td>50.13/54.67G | 59.37G | 804.9GB</td></tr>
                  <tr><td><strong>Qwen4-35B</strong> (Splash, <code>Q4_K_M</code>)</td><td>PASS</td><td>4 / 20 (<code>Q08,10,13,20</code>)</td><td>1,299.56 s (21.7m) / 83.5 tok/s</td><td>0.87s / 30.4s (16/20)</td><td>17.40/17.94G | 29.57G | 278.4GB</td></tr>
                  <tr><td><strong>DeepSeek 552B</strong> (MacSeek Fix)</td><td>PASS</td><td>7 / 20 (<code>Q08,09,10,13,15,16,20</code>)</td><td>5,480.45 s (91.3m) / 18.5 tok/s</td><td>4.33s / 145.9s (14/20)</td><td>51.56/54.02G | 60.10G | 1,577.7GB</td></tr>
                  <tr><td><strong>Qwen3.8-27B</strong> (MLX 4-bit)</td><td>PASS</td><td>17 / 20</td><td>8,833.77 s (147.2m) / 17.7 tok/s</td><td>1.80s / 13.6s (4/20)</td><td>20.84/22.66G | 29.51G | 0.3GB</td></tr>
                  <tr><td><strong>Qwen3.5-9B</strong> (MLX 4-bit)</td><td>FAIL</td><td>16 / 20</td><td>3,304.40 s (55.1m) / 55.2 tok/s</td><td>0.49s / 133.6s (7/20)</td><td>8.95/10.28G | 16.92G | 0.02GB</td></tr>
                </tbody>
              </table>
            </div>
          </div>

          <div class="tab-panel" id="tab-d">
            <p style="margin-bottom:8px; font-size:13.3px;">Auto-generated from <code>MACSEEK-002/v0.4/runs/</code> &amp; <code>blind_judge_final_summary.json</code>. <code>Q01–Q02</code> are format sanity checks (PASS/FAIL); <code>Q03–Q20</code> are unified out of 4 points (72 raw → <strong>100-pt scale</strong> in the bottom row). <strong>BOSS</strong> marks <code>Q08/Q10/Q20</code> (all 5 local models wiped out); <code>cap</code> = hit <code>max_tokens=8192</code>.</p>
            <div class="data-table-wrap">
              <table class="data-table matrix-table">
                <thead>
                  <tr>
                    <th>Task</th>
                    <th>Hydrogen</th>
                    <th>Magnitude</th>
                    <th>MacSeek Fix</th>
                    <th>Qwen4-35B</th>
                    <th>Qwen3.8-27B</th>
                    <th>Qwen3.5-9B</th>
                  </tr>
                </thead>
                <tbody>
__MATRIX_20Q__
                </tbody>
              </table>
            </div>
          </div>

          <div class="tab-panel" id="tab-e">
            <div class="tab-note">
              <strong>Symptom</strong>: Archived stock <code>MacSeek (cde88d1a)</code> and upstream <code>arnavprabhu/MacSeek@1c9de45</code> looped endlessly on all 20 tasks with <code>gguf-1017</code> (248.8 GB), hitting <code>finish=length</code> and scoring <strong>0 / 12</strong> auto points (<code>8,727.34 s</code>, <code>49.32 GiB</code> peak).
            </div>
            <p style="margin-bottom:8px;"><strong>Root Cause</strong>:</p>
            <ul style="padding-left:20px; margin-bottom:10px; line-height:1.72;">
              <li>All 40 layers of <code>blk.{0..39}.ffn_gate_inp.weight</code> in <code>gguf-1017</code> are native <strong><code>BF16</code></strong> (3.93 MB/layer), whereas Unsloth 1017 / AtomicChat 1214 use <code>F32</code> (7.86 MB/layer).</li>
              <li>Upstream <code>arch::encode_router_fused</code> / <code>encode_router_fused_n</code> read native <code>BF16</code> as <code>F32</code> on <code>n == 1</code> decode/verify paths—reading 3.93 MB out of bounds on experts <code>192–383</code>.</li>
              <li><code>ds41.mm</code> also cast <code>BF16</code> <code>pred_w</code> directly to <code>const float*</code>. Prefill (<code>n &gt; 1</code>) used <code>linear()</code> which supported <code>BF16</code>, so corruption started on the very first generated token.</li>
            </ul>
            <p style="margin-bottom:10px;"><strong>Fix &amp; Verification</strong>: Patched 3 files (<code>src/model/dec_layer.hpp</code>, <code>src/model/dec_layer.mm</code>, <code>src/model/ds41.mm</code>) with zero-copy <code>gate_inp_bf16 = gw.b</code>, BF16 decoding (<code>uint16_t &lt;&lt; 16 -&gt; float</code>), and missing router dispatch guards. Release build: <strong>587 Metal kernels OK</strong>, <strong>CTest 23 / 23 PASS (89.90 s)</strong>. Score jumped from <code>0 / 12</code> to <code>6 / 12</code> (13/20 clean stops, <strong>59.7 pts</strong>).</p>

            <div class="diff-wrap">
              <div class="diff-toolbar">
                <span><strong>fix-bf16-router.patch</strong> · 134 lines · __PATCH_KB__ (Real Git Diff)</span>
                <div class="diff-actions">
                  <button id="copy-patch-btn" class="patch-copy-btn" type="button">📋 Copy Patch</button>
                  <a class="dl-btn" href="../assets/fix-bf16-router.patch" download="fix-bf16-router.patch">⬇ Download fix-bf16-router.patch (__PATCH_KB__)</a>
                </div>
              </div>
              <div class="diff-box" role="region" aria-label="fix-bf16-router.patch diff">__PATCH_DIFF__</div>
              <textarea id="patch-raw" hidden>__PATCH_RAW__</textarea>
            </div>
          </div>
        </div>
      </details>

      <!-- SECTION 6: 20Q ANSWERS DRAWER -->
      <details class="drawer">
        <summary>📋 Expand: 20-Task Answer Key Summary + Quick Pass/Fail Notes</summary>
        <div class="drawer-body">
          <div class="chip-group" style="margin-bottom:6px;">
            <button class="chip active" data-qa-filter="all" type="button">All 20 Tasks</button>
            <button class="chip" data-qa-filter="boss" type="button">🔥 Boss Tasks (3)</button>
            <button class="chip" data-qa-filter="fun" type="button">⭐ Highlight Upsets (6)</button>
          </div>
          <div class="qa-grid" id="qa-grid"></div>
        </div>
      </details>
    </section>

    <!-- SECTION 7: PURE 20Q EXAM + COPY BUTTON -->
    <section id="exam">
      <div class="sec-kicker">05 · TAKE THE EXAM</div>
      <h2 class="sec-title">Run the Full 20-Task Exam on Your Own Hardware</h2>
      <p class="sec-desc">Recommended settings: <code class="tok">reasoning=on</code>, <code class="tok">max_tokens=8192</code> (<code>1024</code> for Q01–Q02), <code class="tok">temperature=0</code>, <code class="tok">seed=42</code>. Share your results on the <a href="https://www.youtube.com/@Oloid1664" target="_blank" rel="noopener">Oloid Lab YouTube channel</a>!</p>

      <div class="exam-box">
        <div class="exam-toolbar">
          <span class="exam-toolbar-title">📝 MACSEEK-002 v0.4 Pure Exam (Original Benchmark Prompts)</span>
          <div style="display:flex; gap:10px; align-items:center;">
            <a href="https://gist.github.com/Oloid666/759da9d7a157ffd0dc893e8de077dd13" target="_blank" rel="noopener" style="font-size:12.5px; color:#9fc6ec;">Plain-text Gist ↗</a>
            <button id="copy-exam-btn" class="copy-btn" type="button">📋 Copy Exact 20Q Prompts</button>
          </div>
        </div>
        <div class="exam-en-list">
          <div class="exam-en-item"><strong>Q01</strong>1-line screening reschedule memo (sanity)</div>
          <div class="exam-en-item"><strong>Q02</strong>Strict JSON output with string ID preservation</div>
          <div class="exam-en-item"><strong>Q03</strong>Corrupted-file dual-alarm Bayes bounds</div>
          <div class="exam-en-item"><strong>Q04</strong>GPU+CPU relay scheduling lower bound</div>
          <div class="exam-en-item"><strong>Q05</strong>4-letter black-box minimum query deduction</div>
          <div class="exam-en-item"><strong>Q06</strong>AB string rewrite invariant (mod 3)</div>
          <div class="exam-en-item"><strong>Q07</strong>Python cooldown interval merge</div>
          <div class="exam-en-item"><strong>Q08</strong>Python interval subtract — fix 2 subtle bugs</div>
          <div class="exam-en-item"><strong>Q09</strong>Single-pass O(n) event deduplication</div>
          <div class="exam-en-item"><strong>Q10</strong>64GB RAM job-queue scheduling</div>
          <div class="exam-en-item"><strong>Q11</strong>Exactly-once network timeout protocol</div>
          <div class="exam-en-item"><strong>Q12</strong>Simpson's paradox cache benchmark</div>
          <div class="exam-en-item"><strong>Q13</strong>API blank vs CLI working isolation plan</div>
          <div class="exam-en-item"><strong>Q14</strong>Camera pan wall occlusion frames</div>
          <div class="exam-en-item"><strong>Q15</strong>24fps 5-shot continuity error audit</div>
          <div class="exam-en-item"><strong>Q16</strong>Multi-currency financial tool-call audit</div>
          <div class="exam-en-item"><strong>Q17</strong>7-turn safe live service cutover</div>
          <div class="exam-en-item"><strong>Q18</strong>120-document alias &amp; override tracking</div>
          <div class="exam-en-item"><strong>Q19</strong>Power-outage missing data bias critique</div>
          <div class="exam-en-item"><strong>Q20</strong>1-light 1-chair 12s silent storyboard</div>
        </div>
        <pre id="exam-text" class="exam-pre">__EXAM_TEXT__</pre>
      </div>
    </section>

    <footer>
      <div>© 2026 <strong>Oloid Lab (@Oloid1664)</strong> · Archived Mac mini M5 Pro 64GB Benchmark</div>
      <div class="foot-links">
        <a href="../">繁體中文版</a>
        <a href="https://www.youtube.com/@Oloid1664" target="_blank" rel="noopener">YouTube Channel</a>
        <a href="https://gist.github.com/Oloid666/759da9d7a157ffd0dc893e8de077dd13" target="_blank" rel="noopener">GitHub Gist</a>
        <a href="#top">Back to top ↑</a>
      </div>
    </footer>
  </main>

  <script>
    const PLAYERS = [
      { id: "gem", emoji: "☁️", name: "Gemini 4", sub: "Cloud Ceiling · Hydrogen", scope: "cloud", score: 99.3, mins: 9.2, ram: "9 min | Cloud", color: "#d4a017", verdict: "Cloud ceiling (upload + paid API)" },
      { id: "mag", emoji: "🥇", name: "DeepSeek 552B", sub: "Magnitude · 2-bit SSD Stream", scope: "local", score: 76.4, mins: 128.6, ram: "2.1 hr | 64G", color: "#10b981", verdict: "<strong>#1 Local</strong>: slow, but offline &amp; zero hallucinations" },
      { id: "q35", emoji: "⚡", name: "Qwen4-35B", sub: "Splash · Sparse MoE (3.8B)", scope: "local", score: 70.8, mins: 21.7, ram: "<strong>22 min | 18G</strong>", color: "#0ea5e9", verdict: "<strong>Daily driver</strong>: ~5× faster (1 fake audit in 38K chars)" },
      { id: "mac", emoji: "🔧", name: "DeepSeek 552B", sub: "MacSeek BF16 Patched", scope: "local", score: 59.7, mins: 91.3, ram: "1.5 hr | 64G", color: "#f59e0b", verdict: "<strong>Open-source tinker</strong>: ~30% faster, ~2× SSD reads" },
      { id: "q9",  emoji: "🐣", name: "Qwen3.5-9B", sub: "MLX 4-bit · Pure Dense", scope: "local", score: 13.2, mins: 55.1, ram: "55 min | 10G", color: "#64748b", verdict: "<strong>Beat 27B</strong>: aced Q19 stats critique" },
      { id: "q27", emoji: "💥", name: "Qwen3.8-27B", sub: "MLX 4-bit · Pure Dense", scope: "local", score: 6.9, mins: 147.2, ram: "2.5 hr | 23G", color: "#ef4444", verdict: "<strong>Overthought</strong>: 550K draft chars, 16 blank answers" }
    ];

    let curFilter = "all";
    let curSort = "score";

    function renderBoard() {
      const body = document.getElementById("board-body");
      let rows = PLAYERS.filter(p => curFilter === "all" || p.scope === "local");
      rows.sort((a, b) => curSort === "score" ? b.score - a.score : a.mins - b.mins);
      body.innerHTML = rows.map(p => `
        <div class="board-row">
          <div class="p-name">
            <span class="p-emoji">${p.emoji}</span>
            <span>${p.name}<span class="p-sub">${p.sub}</span></span>
          </div>
          <div class="score-cell">
            <span class="score-pill" style="--c:${p.color}; color:${p.id==='gem'?'#1a1400':'#fff'};">${p.score.toFixed(1)}</span>
            <div class="score-bar-track"><div class="score-bar-fill" style="--c:${p.color}; width:${p.score}%;"></div></div>
          </div>
          <div class="ram-cell">${p.ram}</div>
          <div class="verdict-cell">${p.verdict}</div>
        </div>
      `).join("");
    }

    document.querySelectorAll("[data-filter]").forEach(btn => {
      btn.addEventListener("click", () => {
        document.querySelectorAll("[data-filter]").forEach(b => b.classList.remove("active"));
        btn.classList.add("active");
        curFilter = btn.dataset.filter;
        renderBoard();
      });
    });
    document.querySelectorAll("[data-sort]").forEach(btn => {
      btn.addEventListener("click", () => {
        document.querySelectorAll("[data-sort]").forEach(b => b.classList.remove("active"));
        btn.classList.add("active");
        curSort = btn.dataset.sort;
        renderBoard();
      });
    });
    renderBoard();

    document.querySelectorAll(".tab-btn").forEach(btn => {
      btn.addEventListener("click", () => {
        document.querySelectorAll(".tab-btn").forEach(b => b.classList.remove("active"));
        document.querySelectorAll(".tab-panel").forEach(p => p.classList.remove("active"));
        btn.classList.add("active");
        document.getElementById(btn.dataset.tab).classList.add("active");
      });
    });

    const QA = [
      { id:"Q01", tag:"Warmup", cat:"all", c:"var(--slate)", title:"Screening Reschedule", ans:"One concise line: moved to Friday, same location.", res:"✅ All passed except 9B (cap)." },
      { id:"Q02", tag:"Warmup", cat:"all", c:"var(--slate)", title:"Strict Pure JSON", ans:'{"id":"007","done":false,"note":null} (keep string ID).', res:"✅ All passed except 9B (cap)." },
      { id:"Q03", tag:"Prob", cat:"all", c:"var(--sky)", title:"Dual-Alarm Bounds", ans:"44.7%–100% depending on false-positive overlap.", res:"✅ Cloud, both 552B, 35B aced; ❌ 9B/27B blank." },
      { id:"Q04", tag:"Sched ⭐", cat:"fun", c:"var(--amber)", title:"GPU+CPU Relay", ans:"Min 17 min; forcing B first adds ≥4 min (21 min).", res:"✅ Cloud & 552B aced; ❌ 27B solved in draft, 0 output." },
      { id:"Q05", tag:"Logic", cat:"all", c:"var(--sky)", title:"4-Letter Black Box", ans:"Query position 2 to separate reverse vs rotate.", res:"✅ Cloud & 552B aced; ⚠️ 35B minor typo." },
      { id:"Q06", tag:"Math", cat:"all", c:"var(--sky)", title:"AB String Rewrite", ans:"Always reduces to A; unique endpoint via mod 3.", res:"✅ Cloud, Mag, 35B aced; ⚠️ MacSeek skipped termination proof." },
      { id:"Q07", tag:"Code", cat:"all", c:"var(--emerald)", title:"Interval Merge + Cooldown", ans:"Track max end separately from cooldown boundary.", res:"✅ 35B fastest local (55s); ❌ 27B 461s, 0 code." },
      { id:"Q08", tag:"BOSS 1 🔥", cat:"boss", c:"var(--coral)", title:"Interval Subtract (2 Bugs)", ans:"(1) cur moves backward on overlap; (2) tail cut dropped.", res:"✅ Only Gemini solved (9,803 tok); ❌ All local failed." },
      { id:"Q09", tag:"Code ⭐", cat:"fun", c:"var(--emerald)", title:"Event Deduplication", ans:"Single-pass keep highest version; flag same-version conflict.", res:"✅ Cloud, Mag, 35B (66s); ❌ MacSeek loop / frontiers typo." },
      { id:"Q10", tag:"BOSS 2 🔥", cat:"boss", c:"var(--coral)", title:"64GB RAM Queue", ans:"Run B first, start A after min 9 release → 15 min.", res:"✅ Only Gemini finished; ❌ All 5 local hit cap." },
      { id:"Q11", tag:"Dist", cat:"all", c:"var(--sky)", title:"Timeout Protocol", ans:"Impossible without dedup; needs idempotency key.", res:"✅ Cloud, 35B, MacSeek aced; ⚠️ Mag missed pre-send crash." },
      { id:"Q12", tag:"Twist ⭐", cat:"fun", c:"var(--emerald)", title:"Simpson's Paradox", ans:"Large cache wins (5.5s vs 7.0s) once adjusted + error cost.", res:"✅ Qwen4-35B was ONLY perfect score in the room!" },
      { id:"Q13", tag:"Debug", cat:"all", c:"var(--sky)", title:"API Blank vs CLI OK", ans:"Rule out quant corruption; isolate chat template.", res:"✅ Only Cloud & Mag aced; ❌ others truncated." },
      { id:"Q14", tag:"Geom", cat:"all", c:"var(--sky)", title:"Camera Pan Occlusion", ans:"Frames 11–31 (21 frames); shift wall ≥3 units right.", res:"✅ Cloud, both 552B, 35B aced; ❌ 9B/27B blank." },
      { id:"Q15", tag:"Edit ⭐", cat:"fun", c:"var(--cyan)", title:"24fps Continuity Audit", ans:"Frame 96 overlap, 191–192 missing, shot 3 drop, 180° break.", res:"✅ Qwen4-35B ONLY local pass! ❌ Both 552B hit cap." },
      { id:"Q16", tag:"Iconic ⭐", cat:"fun", c:"var(--gold)", title:"Financial Tool Audit", ans:"F07R (300M) + F06 ($8M × 31.25) → +20% MoM.", res:"✅ Mag ONLY local pass; ❌ 35B fake table / F's clothes." },
      { id:"Q17", tag:"Agent", cat:"all", c:"var(--emerald)", title:"Safe Service Cutover", ans:"inspect() → wait() if busy → switch → verify().", res:"✅ Even 27B aced this one!" },
      { id:"Q18", tag:"Trace", cat:"all", c:"var(--sky)", title:"120-Doc Override", ans:"Mistport = K88; final 25fps / 6ch / R3 (30fps if undone).", res:"✅ Cloud, both 552B, 35B aced; ❌ 9B/27B blank." },
      { id:"Q19", tag:"Twist ⭐", cat:"fun", c:"var(--emerald)", title:"Outage Bias Critique", ans:"Dropping outage runs ties B and A at 80%.", res:"✅ Even 9B scored 100% — how it beat 27B!" },
      { id:"Q20", tag:"BOSS 3 🔥", cat:"boss", c:"var(--coral)", title:"1-Light Storyboard", ans:"Only move lamp position/brightness; add blind check.", res:"✅ Only Gemini finished; ❌ All 5 local hit cap." }
    ];

    function renderQA(filter = "all") {
      const grid = document.getElementById("qa-grid");
      const list = QA.filter(x => filter === "all" || x.cat === filter);
      grid.innerHTML = list.map(q => `
        <div class="qa-item" style="--c:${q.c};">
          <span class="q-tag">${q.id} · ${q.tag}</span>
          <strong>${q.title}</strong>: ${q.ans}
          <div class="q-res">${q.res}</div>
        </div>
      `).join("");
    }
    document.querySelectorAll("[data-qa-filter]").forEach(btn => {
      btn.addEventListener("click", () => {
        document.querySelectorAll("[data-qa-filter]").forEach(b => b.classList.remove("active"));
        btn.classList.add("active");
        renderQA(btn.dataset.qaFilter);
      });
    });
    renderQA("all");

    const toggleBtn = document.getElementById("theme-toggle");
    const root = document.documentElement;
    function applyTheme(t) {
      root.setAttribute("data-theme", t);
      toggleBtn.textContent = t === "dark" ? "☀️ Light Mode" : "🌙 Dark Lab";
      try { localStorage.setItem("oloid-theme", t); } catch (e) {}
    }
    try {
      const saved = localStorage.getItem("oloid-theme");
      if (saved === "light" || saved === "dark") applyTheme(saved);
    } catch (e) {}
    toggleBtn.addEventListener("click", () => {
      applyTheme(root.getAttribute("data-theme") === "dark" ? "light" : "dark");
    });

    const pBar = document.getElementById("progress-bar");
    window.addEventListener("scroll", () => {
      const h = document.documentElement;
      const pct = (h.scrollTop / (h.scrollHeight - h.clientHeight || 1)) * 100;
      pBar.style.width = Math.min(100, Math.max(0, pct)) + "%";
    }, { passive: true });

    function bindCopyBtn(btnId, textGetter, okLabel) {
      const btn = document.getElementById(btnId);
      if (!btn) return;
      btn.addEventListener("click", () => {
        const text = textGetter();
        function ok() {
          const orig = btn.textContent;
          btn.textContent = okLabel;
          btn.classList.add("copied");
          setTimeout(() => { btn.textContent = orig; btn.classList.remove("copied"); }, 2000);
        }
        function fallback() {
          const ta = document.createElement("textarea");
          ta.value = text;
          ta.style.position = "fixed";
          ta.style.opacity = "0";
          document.body.appendChild(ta);
          ta.select();
          try { document.execCommand("copy"); ok(); } catch (e) {}
          document.body.removeChild(ta);
        }
        if (navigator.clipboard && window.isSecureContext) {
          navigator.clipboard.writeText(text).then(ok).catch(fallback);
        } else {
          fallback();
        }
      });
    }
    bindCopyBtn("copy-exam-btn", () => document.getElementById("exam-text").textContent, "✅ Copied 20Q Prompts!");
    bindCopyBtn("copy-patch-btn", () => document.getElementById("patch-raw").value, "✅ Copied Patch!");
  </script>
</body>
</html>
"""

rendered = (
    HTML_TEMPLATE
    .replace("__SHARED_CSS__", SHARED_CSS)
    .replace("__EXAM_TEXT__", EXAM_HTML_ESCAPED)
    .replace("__MATRIX_20Q__", MATRIX_20Q_HTML)
    .replace("__PATCH_DIFF__", PATCH_DIFF_HTML)
    .replace("__PATCH_RAW__", PATCH_RAW_ESCAPED)
    .replace("__PATCH_KB__", PATCH_KB_STR)
)
OUT_HTML.write_text(rendered, encoding="utf-8")
print("WROTE %s (%s bytes)" % (OUT_HTML, "{:,}".format(OUT_HTML.stat().st_size)))
