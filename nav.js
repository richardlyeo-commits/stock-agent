/* 분석기 이동 메뉴 (버전 20261226-02: 차트 분석 메뉴 추가)
   하는 일: 모든 분석기 화면 맨 위에 '관심종목 / 거래대금 TOP30 / 미국 / 신호 시험기' 이동 메뉴를 붙입니다.
   새 분석기를 만들면 아래 ITEMS 목록에 한 줄만 추가하면 모든 화면에 메뉴가 생깁니다.
   (각 화면은 <script src="nav.js" defer></script> 한 줄로 이 파일을 불러옵니다) */
(function () {
  // [파일 이름 또는 주소, 메뉴에 보일 이름] — 주소가 http 로 시작하면 새 창으로 열립니다
  var ITEMS = [
    ["index.html", "관심종목"],
    ["top30.html", "거래대금 TOP30"],
    ["us.html", "미국 S&P500"],
    ["e.html", "E안 월10선"],
    ["chart.html", "차트 분석"],
    ["https://claude.ai/artifact/FYYBrESGcoydZR1LER5Hxa", "신호 시험기 ↗"]
  ];
  // 지금 보고 있는 화면의 파일 이름 (주소 끝이 비어 있으면 index.html)
  var here = location.pathname.split("/").pop() || "index.html";

  // 모양(CSS): 화면 맨 위에 붙어 있고, 폭이 좁으면 옆으로 밀어서 볼 수 있음. 색은 각 화면의 색을 따라감
  var css = "#topnav{position:sticky;top:0;z-index:100;display:flex;gap:4px;overflow-x:auto;padding:6px 10px;" +
    "background:var(--card,var(--panel,Canvas));border-bottom:1px solid var(--line,#8886);-webkit-overflow-scrolling:touch}" +
    "#topnav a{flex:0 0 auto;padding:6px 12px;border-radius:99px;font:600 14px/1.2 system-ui,sans-serif;text-decoration:none;" +
    "color:var(--ink,CanvasText);border:1px solid var(--line,#8886);white-space:nowrap}" +
    "#topnav a.on{background:var(--ink,CanvasText);color:var(--card,var(--panel,Canvas));border-color:transparent}";
  var st = document.createElement("style"); st.textContent = css; document.head.appendChild(st);

  var nav = document.createElement("nav");
  nav.id = "topnav"; nav.setAttribute("aria-label", "분석기 이동 메뉴");
  ITEMS.forEach(function (it) {
    var a = document.createElement("a");
    a.href = it[0]; a.textContent = it[1];
    if (/^https?:/.test(it[0])) { a.target = "_blank"; a.rel = "noopener"; }
    if (it[0] === here) { a.className = "on"; a.setAttribute("aria-current", "page"); }
    nav.appendChild(a);
  });
  function put() { document.body.insertBefore(nav, document.body.firstChild); }
  if (document.body) put(); else document.addEventListener("DOMContentLoaded", put);
})();
