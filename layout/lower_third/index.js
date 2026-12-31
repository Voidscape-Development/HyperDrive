// Lower thirds: the ones shown from HyperDrive's Lower Third tab, one in
// each position (lower_third.active.left, .center and .right), each with its
// text, picture, style and color. One slides in when it's shown and out
// when it's hidden; one shown over another takes its place. Tokens in the
// text ({p1}, {phase}...) are filled in from the state, and follow it.

const POSITIONS = ["left", "center", "right"];

// What each token is. Any other is a path in the state:
// {tournamentInfo.hashtag}, {score.1.team.1.score}
const TOKENS = {
  p1: (s) => s.teams[0].name,
  p2: (s) => s.teams[1].name,
  score1: (s) => s.teams[0].team.score,
  score2: (s) => s.teams[1].team.score,
  phase: (s) => s.score.phase,
  match: (s) => s.score.match,
  best_of: (s) => s.score.best_of_text,
  tournament: (s) => _.get(s.data, "tournamentInfo.tournamentName"),
  event: (s) => _.get(s.data, "tournamentInfo.eventName"),
  c1: (s) => _.get(s.data, "commentary.1.name"),
  c2: (s) => _.get(s.data, "commentary.2.name"),
};

// The text with its tokens filled in; those with no value show nothing
const fill = (text, s) =>
  String(text || "")
    .replace(/\{([\w.]+)\}/g, (_match, token) => {
      const value = TOKENS[token] ? TOKENS[token](s) : _.get(s.data, token);
      return value == null || typeof value === "object" ? "" : value;
    })
    .trim();

// A path from HyperDrive's folder, or a URL
const picture = (image) => (/^(https?:|data:)/.test(image) ? image : HD.asset(image));

// Puts a lower third in its position's card. options: HD.set()'s
const setCard = (position, card, s, options) => {
  const sel = `.slot_${position} .card`;
  const [title, subtitle] = [fill(card.title, s), fill(card.subtitle, s)];
  $(sel)
    .attr("class", `card style_${card.style || "default"}`)
    .toggleClass("no_title", !title)
    .toggleClass("no_subtitle", !subtitle)
    .toggleClass("no_image", !card.image)
    .css("--color", card.color || "");
  HD.set(`${sel} .image`, HD.img(card.image && picture(card.image)), options);
  HD.set(`${sel} .title`, title, options);
  HD.set(`${sel} .subtitle`, subtitle, options);
};

// Each position's animation
const timelines = {};

HD.layout({
  subscribe: ["lower_third", "score", "tournamentInfo", "commentary"],

  settings: {
    // "all", or only one of "left", "center" and "right"
    position: "all",
  },

  init(settings) {
    const shown = POSITIONS.includes(settings.position) ? [settings.position] : POSITIONS;
    HD.render(
      ".container",
      shown.map(
        (position) => HD.html`
          <div class="slot slot_${position}">
            <div class="card">
              <div class="image"></div>
              <div class="info"><div class="title"></div><div class="subtitle"></div></div>
            </div>
          </div>`,
      ),
    );
  },

  // The cards have their own animation: the layout's is for Display Controls
  intro(tl) {
    tl.from(".container", { autoAlpha: 0, duration: 0.2 });
  },

  update(s) {
    for (const position of POSITIONS) {
      const sel = `.slot_${position} .card`;
      if ($(sel).length === 0) continue;
      const path = ["lower_third", "active", position];
      const card = _.get(s.data, path);
      // The same one, shown again or not, has the same key: it may have
      // been edited, and what its tokens stand for may have changed
      if (_.get(card, "key") === _.get(s.old, [...path, "key"])) {
        if (card) setCard(position, card, s);
        continue;
      }
      if (timelines[position]) timelines[position].kill();
      const tl = (timelines[position] = gsap.timeline());
      if (Number(gsap.getProperty(sel, "opacity"))) {
        tl.to(sel, { autoAlpha: 0, y: 30, duration: 0.3, ease: "power2.in" });
      }
      if (!card) continue;
      // No fade: the card is hidden
      tl.call(() => setCard(position, card, s, { duration: 0 })).fromTo(
        sel,
        { autoAlpha: 0, y: 30 },
        { autoAlpha: 1, y: 0, duration: 0.45, ease: "power3.out" },
      );
    }
  },
});
