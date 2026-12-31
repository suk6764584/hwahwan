/* 첫 화면에서 가게 이름으로 찾기. 최근 몇 주에 처음 추천된 집이나 백년가게면 그 쪽으로, 아니면 직접 만드는 쪽으로 간다.
   이름표가 늦을 때, 못 받았을 때, 찾는 이름이 없을 때를 저마다 다른 말로 알린다 */
$$("[data-go]").forEach((form) => {
  const input = $("input", form),
    panel = $("[data-panel]", form),
    list = $("[data-hits]", form),
    state = $("[data-state]", form),
    mine = form.getAttribute("action");
  let rows = null; // 아직 못 받았으면 null
  const tell = (text, again) =>
    state.replaceChildren(
      text,
      ...(again
        ? [" ", tag("button", { type: "button", className: "link", textContent: "다시 불러오기", onclick: again })]
        : []),
    );
  const get = async () => {
    if (rows) return;
    try {
      const all = await load("n/shops.json", () => tell("가게 이름을 불러오고 있어요."));
      rows = all.map(([name, what, path]) => ({ name, what, href: root + path, key: norm(name) }));
      tell("");
    } catch {
      tell(
        offline()
          ? "인터넷이 끊겨서 가게 이름을 못 불러왔어요."
          : "가게 이름을 못 불러왔어요. 직접 만들어 보내거나 다시 불러와 보세요.",
        get,
      );
    }
    show();
  };
  const find = (q) =>
    rows
      .filter((r) => r.key.includes(q))
      .sort((a, b) => b.key.startsWith(q) - a.key.startsWith(q) || a.key.length - b.key.length);
  const fresh = (name) => ({
    name: `「${name}」 직접 만들기`,
    what: rows ? "목록에 없는 가게" : "",
    href: `${mine}#n=${encodeURIComponent(name)}`,
  });
  function show() {
    const name = clean(input.value, 14),
      q = norm(name),
      hits = rows && q ? find(q).slice(0, 5) : [];
    panel.hidden = !name;
    list.replaceChildren(
      ...(name ? [...hits, fresh(name)] : []).map((r) =>
        tag(
          "li",
          {},
          tag("a", { href: r.href }, tag("b", { textContent: r.name }), tag("span", { textContent: r.what })),
        ),
      ),
    );
    if (rows)
      tell(q && !hits.length ? "최근 추천과 백년가게 명단에 없는 이름이에요. 직접 만들어 보낼 수 있어요." : "");
  }
  input.addEventListener("focus", get);
  input.addEventListener("input", () => {
    show();
    get();
  });
  addEventListener("online", () => input.value && get());
  addEventListener("click", (e) => {
    if (!form.contains(e.target)) panel.hidden = true;
  });
  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const name = clean(input.value, 14);
    if (!name) {
      input.focus();
      toast("가게 이름을 적어 주세요.");
      return;
    }
    await get();
    const same = (rows || []).filter((r) => r.key === norm(name));
    if (!rows || same.length > 1) show();
    else location.href = (same[0] || fresh(name)).href;
  });
});
