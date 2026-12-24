/* 종목 바로가기 팝업 (버전 20261225-02: 관심종목·미국·E안 화면도 지원)
   하는 일: 오른쪽 아래 '종목 찾기' 버튼을 누르면 이름 목록이 뜨고,
            이름을 누르면 그 종목 카드로 이동합니다. */
(function () {
  // 1. 모양 정하기
  var style = document.createElement("style");
  style.textContent =
    "#findBtn{position:fixed;right:14px;bottom:80px;z-index:200;padding:12px 16px;border-radius:99px;border:0;background:#2b5fb4;color:#fff;font-size:15px}" +
    "#findBox{width:90%;max-width:420px;max-height:75vh;border-radius:12px}" +
    "#findBox button{display:block;width:100%;text-align:left;padding:12px;margin:4px 0;font-size:16px}";
  document.head.appendChild(style);

  // 2. 버튼과 팝업 창 만들기
  var btn = document.createElement("button");
  btn.id = "findBtn"; btn.textContent = "종목 찾기";
  var box = document.createElement("dialog");
  box.id = "findBox";
  document.body.append(btn, box);

  // 3. 버튼을 누르면: 지금 화면에 있는 카드에서 이름을 모아 목록을 만듦
  btn.onclick = function () {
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
