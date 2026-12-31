/* 옆으로 넘기는 골목 */
$$(".turn").forEach((bar) => {
  const row = bar.previousElementSibling,
    items = [...row.children],
    step = () => (items[1] ? items[1].offsetLeft - items[0].offsetLeft : row.clientWidth);
  const show = () => {
    $("[data-count]", bar).textContent =
      `${Math.min(items.length, Math.round(row.scrollLeft / step()) + 1)} / ${items.length}`;
  };
  const go = (d) => {
    const by = Math.max(1, Math.floor(row.clientWidth / step())) * step(),
      end = row.scrollLeft + row.clientWidth > row.scrollWidth - 8;
    row.scrollTo({ left: d > 0 && end ? 0 : row.scrollLeft + d * by, behavior: "smooth" });
  };
  $("[data-prev]", bar).addEventListener("click", () => go(-1));
  $("[data-next]", bar).addEventListener("click", () => go(1));
  row.addEventListener("scroll", show, { passive: true });
  show();
});

/* 새 주 자료가 늦으면 지금 보이는 것이 어느 주인지 알린다 */
$$("[data-due]").forEach((p) => {
  if (Date.now() > Date.parse(`${p.dataset.due}T00:00+09:00`) + 1728e5)
    p.textContent = `이번 주 업데이트가 늦어지고 있어요. 지금은 ${p.dataset.week}에 측정한 가게가 보여요.`;
});

/* 전국 백년가게에서 이름으로 찾기 */
$$("[data-find]").forEach((form) => {
  const folds = $$(".folds details").map((d) => [
    d,
    $$("li", d).map((li) => [li, norm($("strong", li).textContent)]),
  ]);
  form.hidden = false;
  $("input", form).addEventListener("input", (e) => {
    const q = norm(e.target.value);
    let hits = 0;
    for (const [fold, rows] of folds) {
      let here = 0;
      for (const [li, name] of rows) {
        li.hidden = !!q && !name.includes(q);
        here += !li.hidden;
      }
      fold.hidden = !here;
      fold.open = !!q && here > 0;
      hits += here;
    }
    $("[data-hits]", form).textContent = !q
      ? ""
      : hits
        ? `${hits}곳 찾았어요.`
        : "명단에 없는 가게예요. 「직접 만들기」에서 보낼 수 있어요.";
  });
});
