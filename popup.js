/* 종목 바로가기 팝업 (버전 20261225-03: 버튼을 끌어서 옮길 수 있음
   하는 일: 오른쪽 아래 '종목 찾기' 버튼을 누르면 이름 목록이 뜨고,
            이름을 누르면 그 종목 카드로 이동합니다. */
(function () {
  // 1. 모양 정하기
  var style = document.createElement("style");
  style.textContent =
    "#findBtn{position:fixed;right:14px;bottom:80px;z-index:200;padding:12px 16px;border-radius:99px;border:0;background:#2b5fb4;color:#fff;font-size:15px;touch-action:none;user-select:none;-webkit-user-select:none}" +
    "#findBox{width:90%;max-width:420px;max-height:75vh;border-radius:12px}" +
    "#findBox button{display:block;width:100%;text-align:left;padding:12px;margin:4px 0;font-size:16px}";
  document.head.appendChild(style);

  // 2. 버튼과 팝업 창 만들기
  var btn = document.createElement("button");
  btn.id = "findBtn"; btn.textContent = "종목 찾기";
  var box = document.createElement("dialog");
  box.id = "findBox";
  document.body.append(btn, box);

  // 2-1. 버튼 끌어 옮기기: 누른 채 움직이면 옮겨지고, 옮긴 자리는 이 기기에 기억됨
  var start = null, moved = false;
  function place(x, y) {                            // 화면 밖으로 나가지 않게 놓기
    x = Math.max(0, Math.min(x, document.documentElement.clientWidth - btn.offsetWidth));
    y = Math.max(0, Math.min(y, window.innerHeight - btn.offsetHeight));
    btn.style.left = x + "px"; btn.style.top = y + "px";
    btn.style.right = "auto"; btn.style.bottom = "auto";
  }
  try {                                             // 지난번에 옮긴 자리 불러오기
    var saved = JSON.parse(localStorage.getItem("findBtnPos"));
    if (saved) place(saved.x, saved.y);
  } catch (e) {}
  btn.onpointerdown = function (e) {                // 손가락(마우스)을 댄 순간
    var r = btn.getBoundingClientRect();
    start = { x: e.clientX, y: e.clientY, left: r.left, top: r.top };
    moved = false;
    btn.setPointerCapture(e.pointerId);
  };
  btn.onpointermove = function (e) {                // 끄는 중
    if (!start) return;
    var dx = e.clientX - start.x, dy = e.clientY - start.y;
    if (Math.abs(dx) + Math.abs(dy) > 8) moved = true;   // 살짝 흔들린 것은 '누르기'로 봄
    if (moved) place(start.left + dx, start.top + dy);
  };
  btn.onpointerup = btn.onpointercancel = function () {  // 손을 뗀 순간: 자리 저장
    if (start && moved) {
      var r = btn.getBoundingClientRect();
      try { localStorage.setItem("findBtnPos", JSON.stringify({ x: r.left, y: r.top })); } catch (e) {}
    }
    start = null;
  };
  window.addEventListener("resize", function () {   // 폰을 돌려도 화면 안에 있게
    if (btn.style.left) place(parseFloat(btn.style.left), parseFloat(btn.style.top));
  });

  // 3. 버튼을 누르면: 지금 화면에 있는 카드에서 이름을 모아 목록을 만듦
  btn.onclick = function (e) {
    if (moved && e.detail) { moved = false; return; }   // 끌어서 옮긴 직후에는 목록을 열지 않음
    box.innerHTML = "";
    var close = document.createElement("button");
    close.textContent = "✕ 닫기";
    close.onclick = function () { box.close(); };
    box.appendChild(close);

    document.querySelectorAll(".card").forEach(function (card) {
      // 이름 칸: 보통은 .name, E안 화면은 굵은 글씨(b)
      var name = card.querySelector(".name") || card.querySelector(":scope > b");
      if (card.parentElement.closest(".card")) return;   // 카드 속 상세 카드는 건너뜀 (중복 방지)
      if (!name || !card.offsetParent) return;      // 이름이 없거나 숨은 카드는 건너뜀
      var score = card.querySelector(".score");
      var item = document.createElement("button");
      var company = card.querySelector(".co");        // 미국 화면의 회사 이름
      item.textContent = name.textContent + (company ? " " + company.textContent : "") + (score ? "  (" + score.textContent + ")" : "");
      item.onclick = function () {                  // 4. 이름을 누르면 그 카드로 이동
        box.close();
        card.style.scrollMarginTop = "60px";        // 위쪽 메뉴에 가리지 않게 여유
        card.scrollIntoView({ behavior: "smooth" });
        card.style.outline = "4px solid #f0a500";   // 찾은 카드를 2초간 노란 테두리로 표시
        setTimeout(function () { card.style.outline = ""; }, 2000);
      };
      box.appendChild(item);
    });
    box.showModal();
  };
})();
