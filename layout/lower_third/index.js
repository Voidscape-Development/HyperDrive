// Lower thirds: the ones shown from HyperDrive's Lower Third tab, one in
// each channel (lower_third.active.<channel>), each with its text, picture,
// position, style and color. A style (lower_third.styles, by its id) is its
// look: what it's filled with, its colors, accent bar, corners, font and the
// way it comes in. One comes in when it's shown and leaves when
// it's hidden; one shown over another of its channel takes its place, and
// those of other channels in the same position stack, sliding to make room
// and to close the gap one leaves. ?channel=<name> shows
// only that channel's. Tokens in the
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

// How a card comes in, by its style's motion; it leaves the other way round
const MOTIONS = {
  slide: { from: { autoAlpha: 0, y: 30 }, to: { autoAlpha: 1, y: 0 } },
  fade: { from: { autoAlpha: 0 }, to: { autoAlpha: 1 } },
  wipe: { from: { autoAlpha: 1, clipPath: "inset(0% 100% 0% 0%)" }, to: { clipPath: "inset(0% 0% 0% 0%)" } },
  pop: { from: { autoAlpha: 0, scale: 0.8 }, to: { autoAlpha: 1, scale: 1, ease: "back.out(1.7)" } },
};
// A card as none of them left it
const RESTING = { y: 0, scale: 1, clipPath: "none" };

// A lower third's style: the first one's for one that isn't there
const styleOf = (card, s) => {
  const styles = _.get(s.data, "lower_third.styles") || [];
  return _.find(styles, { id: _.get(card, "style") }) || styles[0] || {};
};
const motionOf = (card, s) => MOTIONS[styleOf(card, s).motion] || MOTIONS.slide;

// A path from HyperDrive's folder, or a URL
const picture = (image) => (/^(https?:|data:)/.test(image) ? image : HD.asset(image));

// A channel's cell, made the first time it shows something: it holds the
// card, and takes no room while the card is hidden
const cells = {};
const cellOf = (channel) =>
  (cells[channel] ||= $(
    '<div class="cell"><div class="card"><div class="image"></div>' +
      '<div class="info"><div class="title"></div><div class="subtitle"></div></div></div></div>',
  ));

// Does what moves cells (showing one, hiding one, putting one elsewhere),
// then slides the others of the stack from where they were to their new place
const sliding = (move) => {
  // Not the hidden ones: they have no place to slide from
  const all = $(".cell:visible").toArray();
  const tops = all.map((cell) => cell.getBoundingClientRect().top);
  move();
  all.forEach((cell, i) => {
    const moved = tops[i] - cell.getBoundingClientRect().top;
    if (!moved || !cell.offsetHeight) return;
    const from = Number(gsap.getProperty(cell, "y")) + moved;
    gsap.fromTo(cell, { y: from }, { y: 0, duration: 0.4, ease: "power2.inOut", overwrite: true });
  });
};

// Puts a lower third in its channel's card, in its position. options: HD.set()'s
const setCard = (channel, card, s, options) => {
  const $cell = cellOf(channel);
  const $card = $cell.children();
  const [title, subtitle] = [fill(card.title, s), fill(card.subtitle, s)];
  const slot = `.slot_${POSITIONS.includes(card.position) ? card.position : "left"}`;
  if (!$cell.parent().is(slot)) sliding(() => $cell.appendTo(slot));
  const style = styleOf(card, s);
  const part = (key, value) => `${key}_${style[key] || value}`;
  $card
    .attr("class", `card ${part("fill", "background")} ${part("bar", "left")}`)
    .addClass(`${part("corners", "theme")} ${part("picture", "square")}`)
    .toggleClass("no_title", !title)
    .toggleClass("no_subtitle", !subtitle)
    .toggleClass("no_image", !card.image)
    // Without one, the layout theme's
    .css("--color", card.color || style.accent || "")
    .css("--card-bg", style.background || "")
    .css("--card-text", style.text || "")
    .css("font-family", style.font ? `"${style.font}", var(--font)` : "");
  HD.set($card.find(".image"), HD.img(card.image && picture(card.image)), options);
  HD.set($card.find(".title"), title, options);
  HD.set($card.find(".subtitle"), subtitle, options);
};

// Each channel's animation
const timelines = {};

HD.layout({
  subscribe: ["lower_third", "score", "tournamentInfo", "commentary"],

  settings: {
    // "all", or the name of the only channel to show
    channel: "all",
  },

  init() {
    HD.render(
      ".container",
      POSITIONS.map((position) => HD.html`<div class="slot slot_${position}"></div>`),
    );
  },

  // The cards have their own animation: the layout's is for Display Controls
  intro(tl) {
    tl.from(".container", { autoAlpha: 0, duration: 0.2 });
  },

  update(s) {
    const only = String(s.settings.channel || "all");
    const active = _.get(s.data, "lower_third.active") || {};
    // Also those that are gone, to take their card away
    for (const channel of _.union(Object.keys(active), Object.keys(cells))) {
      if (only !== "all" && channel !== only) continue;
      const path = ["lower_third", "active", channel];
      const card = active[channel];
      // The same one, shown again or not, has the same key: it may have
      // been edited, and what its tokens stand for may have changed
      if (_.get(card, "key") === _.get(s.old, [...path, "key"])) {
        if (card) setCard(channel, card, s);
        continue;
      }
      if (timelines[channel]) timelines[channel].kill();
      const tl = (timelines[channel] = gsap.timeline());
      const $cell = cellOf(channel);
      const el = $cell.children()[0];
      if (Number(gsap.getProperty(el, "opacity"))) {
        const out = motionOf(_.get(s.old, path), s).from;
        tl.to(el, { ...out, duration: 0.3, ease: "power2.in" }).set(el, { autoAlpha: 0 });
      }
      // Out of the others' way while it's hidden: they slide into its place
      tl.call(() => sliding(() => $cell.hide()));
      if (!card) continue;
      // No fade: the card is hidden. The others make room, then it comes in
      tl.call(() =>
        sliding(() => {
          setCard(channel, card, s, { duration: 0 });
          $cell.show();
        }),
      ).fromTo(
        el,
        { ...RESTING, ...motionOf(card, s).from },
        { duration: 0.45, ease: "power3.out", delay: 0.15, ...motionOf(card, s).to },
      );
    }
  },
});
