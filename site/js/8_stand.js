/* 바로 보여주기: 휴대폰을 계산대에 똑바로 세우면 화환이 나타나고 「화환 왔습니다」 하고 말한다 */
const stand = $("[data-standbox]"),
  stage = $(".stage", stand);
let steady = 0,
  lock = null,
  talked = false,
  last = null;
const speak = () => {
  if (talked || !("speechSynthesis" in window)) return;
  talked = true;
  const u = new SpeechSynthesisUtterance(
    now.kind === "집" ? "화환 왔습니다." : `화환 왔습니다. ${now.name} 사장님 계세요?`,
  );
  u.lang = "ko-KR";
  u.rate = 1.05;
  speechSynthesis.cancel();
  speechSynthesis.speak(u);
};
const up = () => {
  if (stand.classList.contains("up")) return;
  const c = $(".paper .bare").cloneNode(true);
  $$("clipPath", c).forEach((p) => {
    const id = p.id;
    p.id = `s${id}`;
    $$(`[clip-path="url(#${id})"]`, c).forEach((i) => i.setAttribute("clip-path", `url(#s${id})`));
  });
  stage.replaceChildren(c);
  $("[data-tell]", stand).textContent = call().replace(", ", ",\n");
  stand.classList.add("up");
  navigator.vibrate?.(60);
  speak();
};
const tilt = (e) => {
  const b = Math.abs(e.beta ?? 0),
    g = Math.abs(e.gamma ?? 0);
  steady = b > 58 && b < 122 && g < 40 ? steady + 1 : 0;
  if (steady > 18 && !stand.classList.contains("up")) {
    up();
    keep(); // 가게에서 정말 세워 보여 준 것이니 보낸 화환으로 담는다
    after.hidden = true;
  }
};
const shut = () => {
  stand.removeAttribute("open");
  stand.classList.remove("up");
  steady = 0;
  talked = false;
  removeEventListener("deviceorientation", tilt);
  lock?.release?.();
  lock = null;
  if ("speechSynthesis" in window) speechSynthesis.cancel();
  document.documentElement.style.overflow = "";
  stage.replaceChildren();
  last?.focus();
};
$$("[data-stand]").forEach((b) =>
  b.addEventListener("click", async () => {
    if (blocked()) return;
    last = b;
    stand.setAttribute("open", "");
    document.documentElement.style.overflow = "hidden";
    $("[data-up]", stand).focus();
    if ("speechSynthesis" in window) speechSynthesis.speak(new SpeechSynthesisUtterance("")); // 아이폰은 손으로 누른 순간에 소리를 열어 두어야 한다
    try {
      if (typeof DeviceOrientationEvent !== "undefined" && DeviceOrientationEvent.requestPermission)
        await DeviceOrientationEvent.requestPermission();
    } catch {
      /* 기울기를 못 읽으면 단추로 */
    }
    addEventListener("deviceorientation", tilt);
    try {
      lock = await navigator.wakeLock?.request("screen");
    } catch {
      /* 화면 켜 두기를 못 해도 이어 간다 */
    }
  }),
);
$("[data-up]", stand).addEventListener("click", up);
$("[data-close]", stand).addEventListener("click", shut);
addEventListener("keydown", (e) => {
  if (e.key === "Escape" && stand.hasAttribute("open")) shut();
});
