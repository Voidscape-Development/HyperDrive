// recent_sets_framed's companion: the two players' character matchups over
// every set between them (score.N.recent_sets.h2h, up to 5, most played
// first), the games each side won and its win rate
const charName = (slot) => (Object.values(slot.character)[0] || {}).name;

const side = (slot, won, lost) => HD.html`
  <div class="set_text">${charName(slot)}</div>
  <div class="set_subtext">${Math.round((won / (won + lost)) * 100)}% WON</div>`;

const matchupRow = (m, i) => {
  const [a, b] = m.games;
  return HD.html`
    <div class="set_container set_${i}">
      <div class="score ${a >= b ? "won" : "lost"}">${a}</div>
      <div class="p1_char"></div>
      <div class="set_col col_1">${side(m.p1, a, b)}</div>
      <div class="set_col col_2">${side(m.p2, b, a)}</div>
      <div class="p2_char"></div>
      <div class="score ${b >= a ? "won" : "lost"}">${b}</div>
    </div>`;
};

HD.layout({
  subscribe: ["score", "game", "tournamentInfo", "commentary"],
  intro(tl) {
    tl.from(".frame", { autoAlpha: 0 }).from(".set_container", { autoAlpha: 0, y: 20, stagger: 0.08 }, "<0.2");
  },

  update(s) {
    for (const { n, player } of s.teams) {
      HD.set(`.player_${n} .sponsor`, player.team);
      HD.set(`.player_${n} .name`, player.name);
    }

    const recent = s.score.recent_sets || {};
    const matchups = _.get(recent, "h2h.matchups", []).slice(0, 5);
    const loading = recent.state === "loading";
    HD.build(".recent_sets_content", [loading, matchups], () =>
      loading
        ? HD.html`<div class="lds-ring"><div></div><div></div><div></div><div></div></div>`
        : matchups.length
          ? matchups.map(matchupRow)
          : HD.html`<div class="empty">No matchups found</div>`,
    );
    if (loading) return;
    matchups.forEach((_m, i) => {
      for (const p of ["p1", "p2"]) {
        s.characters(`.set_${i} .${p}_char`, { source: ["score", s.n, "recent_sets", "h2h", "matchups", i, p] });
      }
    });
  },
});
