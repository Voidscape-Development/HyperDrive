// Tokkon-style versus screen: HUD bars on top with best-of pips, a big
// diamond per player with the character breaking out of its top, and a
// bottom strip with the tournament and match. Page options: avatar (see
// versus.js); body classes no_stage (no stage background) and r3d (3D tilt).
const side = (n) => `
  <div class="bar p${n}">
    <div class="bar_top"><div class="name"></div><div class="pips"></div></div>
    <div class="health"><div class="losers_badge">LOSERS</div></div>
    <div class="meter"><div class="controller"></div><div class="info_grid"></div></div>
  </div>
  <div class="plane p${n}_plane"><div>
    <div class="p${n} cells">${[0, 1, 2, 3].map((i) => `<div class="cell k${i}"><div class="bg"></div><div class="art c${i}"></div></div>`).join("")}</div>
    <div class="p${n} badge"><div class="sponsor_logo"></div></div>
    <div class="p${n} tag"><div class="character_name"></div></div>
  </div></div>`;

document.body.insertAdjacentHTML(
  "afterbegin",
  `<div class="stage"></div>${side(1)}${side(2)}
  <div class="vs">VS</div>
  <div class="strip container">
    <div class="logo"></div><div class="tournament"></div><div class="event"></div>
    <div class="phase"></div><div class="match"></div><div class="best_of"></div>
  </div>`,
);

// Each character (of all the side's players) in its own diamond, the
// players' avatars in one with the avatar option. VS.art's ".character"
// target isn't on this page, so only this fills them.
const fade = { out: { autoAlpha: 0, y: 40, duration: 0.3 }, in: { autoAlpha: 1, y: 0, duration: 0.4 } };
function art(s, t) {
  const base = ["score", s.n, "team", t.n];
  const cells = Object.entries(t.team.player || {}).flatMap(([id, p]) =>
    Object.values(p.character || {})
      .filter((c) => c && Object.keys(c.assets || {}).length)
      .map((c, j) => ({ source: [...base, "player", id], slice_character: [j, j + 1] })),
  );
  const mode = s.settings.avatar;
  $(t.sel("&.cells")).toggleClass("solo", !!mode || cells.length < 2);
  if (mode) {
    const src = (p) => (mode === "online" ? p.online_avatar : HD.asset(p.avatar)) || "./person.svg";
    return t.set("&.cells .c0", HD.html`<div class="player_avatar">${t.players.map((p) => HD.img(src(p)))}</div>`);
  }
  for (let i = 0; i < 4; i++)
    s.characters(t.sel(`&.cells .c${i}`), {
      ...(cells[i] || { source: base, slice_character: [0, 0] }),
      scale_based_on_parent: true,
      ...fade,
    });
}

HD.layout({
  ...HD.layouts.versus,

  intro(tl) {
    tl.from(".p1.bar", { x: -900, duration: 0.7, ease: "power3.out" }, 0)
      .from(".p2.bar", { x: 900, duration: 0.7, ease: "power3.out" }, 0)
      .from(".bg", { scale: 0, rotate: -90, duration: 0.5, ease: "back.out(1.6)", stagger: 0.08 }, 0.2)
      .from(".art", { y: 120, autoAlpha: 0, duration: 0.6, ease: "power3.out", stagger: 0.08 }, 0.5)
      .from(".tag", { autoAlpha: 0, y: 30, duration: 0.4 }, 0.8)
      .from(".vs", { scale: 4, autoAlpha: 0, duration: 0.4, ease: "power2.in" }, 0.6)
      .from(".strip", { y: 140, duration: 0.6, ease: "power3.out" }, 0.3);
  },

  update(s) {
    HD.layouts.versus.update(s);
    const toWin = Math.ceil((Number(s.score.best_of) || 0) / 2);
    for (const t of s.teams) {
      const score = Number(t.team.score) || 0;
      // A pip per game to win, lit for games won; the number without a best of
      t.set(
        ".pips",
        toWin
          ? HD.html`${_.range(toWin).map((i) => HD.html`<span class="pip${i < score ? " lit" : ""}"></span>`)}`
          : HD.html`<span class="num">${score}</span>`,
      );
      if (!s.isTeams) VS.controller(t);
      art(s, t);
    }
  },
});
