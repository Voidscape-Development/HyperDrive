// Lower third: the title and subtitle typed in HyperDrive's Lower Third tab
// (lower_third.active). It slides in when one is shown and out when it's
// hidden; one shown over another takes its place.

let tl;

HD.layout({
  subscribe: ["lower_third"],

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
    if (!s.changed("lower_third.active")) return;
    const active = _.get(s.data, "lower_third.active");
    if (tl) tl.kill();
    tl = gsap.timeline();
    if (Number(gsap.getProperty(".card", "opacity"))) {
      tl.to(".card", { autoAlpha: 0, y: 30, duration: 0.3, ease: "power2.in" });
    }
    if (!active) return;
    tl.call(() => {
      $(".card").toggleClass("no_title", !active.title).toggleClass("no_subtitle", !active.subtitle);
      // No fade: the card is hidden
      HD.set(".title", active.title, { duration: 0 });
      HD.set(".subtitle", active.subtitle, { duration: 0 });
    }).fromTo(".card", { autoAlpha: 0, y: 30 }, { autoAlpha: 1, y: 0, duration: 0.45, ease: "power3.out" });
  },
});
