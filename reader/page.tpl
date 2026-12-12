<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'sha256-@@HASH@@'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'; connect-src 'none'">
<title>@@TITLE@@　·　TraceMyDraft</title>
<style>@@STYLE@@</style>
</head>
<body>
<header id="bar">
  <div class="brand">
    <svg viewBox="0 0 42 42" width="40" height="40" aria-hidden="true" fill="none">
      <path d="M4 10q9-1 17 5 8-6 17-5v24q-10-2-17 4-7-6-17-4z" fill="currentColor"/>
      <path d="M21 15v23 M8 15q6 0 9 3 M8 20q6 0 9 3 M8 25q6 0 9 3 M34 16q-4 0-9 3 M34 21q-4 0-9 3 M34 26q-4 0-9 3" stroke="var(--paper)" stroke-width="1.4"/>
      <path d="M21 1q0 6-6 6 6 0 6 6 0-6 6-6-6 0-6-6" fill="var(--gold)"/>
    </svg>
    <span>Trace My<br>Draft</span>
  </div>
  <nav id="tabs" aria-label="浏览方式"></nav>
  <div class="utils">
    <button type="button" id="smaller" aria-label="缩小正文字号">A−</button>
    <button type="button" id="larger" aria-label="放大正文字号">A＋</button>
    <button type="button" id="theme" aria-label="切换昼夜主题">夜读</button>
  </div>
</header>
<div id="layout">
  <aside>
    <div class="cover">
      <div class="eyebrow" id="edition"></div>
      <h1 id="bookname"></h1>
      <svg class="land" aria-hidden="true" viewBox="0 0 246 76" fill="none" stroke="currentColor" stroke-width="1.35">
        <circle cx="160" cy="28" r="21" stroke="none" fill="var(--sun)"/>
        <path d="M1 55Q45 10 107 50T245 35 M1 43Q42 65 100 41T208 49T246 45 M1 56Q45 41 79 51T151 51T246 49 M0 59H246M28 64h101m18 0h70m-160 5h71m29 0h29m-89 5h37"/>
        <path d="M44 14q5-2 8 2 3-5 8-5M70 23q5-2 8 2 3-5 8-5 M94 9q3-1 6 2 1-4 5-4" stroke-width="1.7"/>
      </svg>
    </div>
    <div class="caption" id="chapcount"></div>
    <nav id="chapters" aria-label="章节目录"></nav>
    <p id="privacy"></p>
  </aside>
  <main aria-label="阅读区" id="main" tabindex="-1"></main>
</div>
<noscript>本机阅读页需要启用 JavaScript，所有内容均在此文件中。</noscript>
<script id="book-data" type="application/json">@@DATA@@</script>
<script>@@SCRIPT@@</script>
</body>
</html>
