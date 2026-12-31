/* 화환 보내기, 감사 인사, 인쇄. 보낸 화환은 이 기기에 담아 두고 월요일에 다시 볼 수 있게 한다 */
const blocked = () => {
  if (mine && !got() && !nameBox.value.trim()) {
    nameBox.focus();
    toast("가게 이름을 먼저 적어 주세요.");
    return true;
  }
  if (bad()) {
    warn.scrollIntoView({ block: "center" });
    return true;
  }
  return false;
};
const after = $("[data-after]");
const keep = (done = "") => {
  if (got()) return;
  const day = new Date(),
    house = now.kind === "집";
  after.hidden = !sent.keep({
    id: mine ? `mine/${now.name}/${house ? "" : now.town}` : data.at,
    at: mine ? "" : data.at,
    name: now.name,
    kind: now.kind,
    town: house ? "" : now.town,
    house,
    had: now.had,
    week: data.week,
    on: `${day.getMonth() + 1}월 ${day.getDate()}일`,
    url: link(),
  });
  $("[data-after-done]", after).textContent = done;
  $("[data-after-name]", after).textContent = now.name;
  $("[data-after-next]", after).hidden = house;
};
$("[data-send]")?.addEventListener("click", async () => {
  if (blocked()) return;
  const done = await give(call(), `${call()} - ${now.from}`, link());
  if (done) keep(done);
  if (after.hidden && done === COPIED) toast(COPIED); // 저장을 막아 둔 브라우저에서도 복사했다는 말은 보인다
});
$("[data-after-close]")?.addEventListener("click", () => (after.hidden = true));
$("[data-thanks]")?.addEventListener("click", () =>
  giveAndTell("화환 잘 받았습니다", `${now.from} 님, 화환 잘 받았습니다! - ${now.name}`, link()),
);
$$("[data-print]").forEach((b) =>
  b.addEventListener("click", () => {
    if (blocked()) return;
    if (mine) $("[data-paperline]").textContent = `${call()} - ${now.from}`;
    window.print();
  }),
);
