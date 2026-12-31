// Lower third: the title and subtitle typed in HyperDrive's Lower Third tab
// (lower_third.active). It slides in when one is shown and out when it's
// hidden; one shown over another takes its place. Tokens in the text
// ({p1}, {phase}...) are filled in from the state, and follow it.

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

// options: HD.set()'s
const setText = (active, s, options) => {
  const [title, subtitle] = [fill(active.title, s), fill(active.subtitle, s)];
  $(".card").toggleClass("no_title", !title).toggleClass("no_subtitle", !subtitle);
  HD.set(".title", title, options);
  HD.set(".subtitle", subtitle, options);
};

let tl;

HD.layout({
  subscribe: ["lower_third", "score", "tournamentInfo", "commentary"],

  settings: {
    // "left", "center" or "right"
    position: "left",
  },

  init(settings) {
    $("body").addClass(`position_${settings.position}`);
  },

  // The card has its own animation: the layout's is for Display Controls
  intro(tl) {
    tl.from(".container", { autoAlpha: 0, duration: 0.2 });
  },

  update(s) {
    const active = _.get(s.data, "lower_third.active");
    if (!s.changed("lower_third.active")) {
      // What its tokens stand for may have changed
      if (active) setText(active, s);
      return;
    }
    if (tl) tl.kill();
    tl = gsap.timeline();
    if (Number(gsap.getProperty(".card", "opacity"))) {
      tl.to(".card", { autoAlpha: 0, y: 30, duration: 0.3, ease: "power2.in" });
    }
    if (!active) return;
    // No fade: the card is hidden
    tl.call(() => setText(active, s, { duration: 0 })).fromTo(
      ".card",
      { autoAlpha: 0, y: 30 },
      { autoAlpha: 1, y: 0, duration: 0.45, ease: "power3.out" },
    );
  },
});
