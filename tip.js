/* 설명 보기 (버전 20261222-05)
   하는 일: 점선 글자나 표시(칩)를 누르면 설명을 '화면 맨 아래 칸'에 보여 줍니다.
   왜: 예전에는 설명 풍선이 옆 글자를 덮어서, 다음 글자를 눌러도 안 열리는 일이 있었습니다.
   각 화면은 <script src="tip.js" defer></script> 한 줄로 이 파일을 불러옵니다. */
(function () {
  // 모양: 화면 아래에 붙어 있는 칸. 큰 글자, 진한 바탕
  var st = document.createElement("style");
  st.textContent = "#tipbar{position:fixed;left:8px;right:8px;bottom:calc(8px + env(safe-area-inset-bottom));z-index:200;max-width:744px;margin:0 auto;" +
    "background:var(--ink);color:var(--bg);border-radius:10px;padding:12px 14px;font-size:16px;line-height:1.5;box-shadow:0 4px 18px rgba(0,0,0,.35)}" +
    "#tipbar b{display:block;margin-bottom:2px}#tipbar[hidden]{display:none}";
  document.head.appendChild(st);

  var bar = document.createElement("div");
  bar.id = "tipbar"; bar.hidden = true; bar.setAttribute("role", "status");
  document.body.appendChild(bar);

  function show(el) {
    var name = document.createElement("b");
    name.textContent = el.textContent.replace(/\s+/g, " ").trim().slice(0, 40);      // 누른 글자
    bar.textContent = "";
    bar.append(name, el.getAttribute("data-tip") || el.getAttribute("title"));       // 그 설명
    bar.hidden = false;
  }
  document.addEventListener("click", function (e) {
    if (e.target.closest("a,button,input,select,label,summary,svg")) { bar.hidden = true; return; }   // 단추·차트는 원래 할 일만
    var el = e.target.closest("[data-tip],[title]");
    if (el && (el.getAttribute("data-tip") || el.getAttribute("title"))) show(el);   // 설명이 있으면 보여 주고
    else bar.hidden = true;                                                          // 다른 곳을 누르면 닫음
  });
  // 키보드: 점선 글자에서 Enter = 보기, Esc = 닫기
  document.addEventListener("keydown", function (e) {
    if (e.key === "Escape") bar.hidden = true;
    else if (e.key === "Enter" && e.target.matches && e.target.matches("[data-tip]")) show(e.target);
  });
})();
