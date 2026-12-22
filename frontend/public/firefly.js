// Das kleine Glühwürmchen, das der Maus hinterherfliegt. Reine Zierde: Klicks gehen hindurch,
// Screenreader sehen es nicht, im Druck fehlt es.
// Maus bewegt sich: hinterher. Maus ruht: es bummelt umher und setzt sich dann unten rechts hin.
// Beim Tippen setzt es sich sofort, damit es nicht über dem Text schwirrt.
// Größe und Farben: tokens.css, Abschnitt „Fliegendes Glühwürmchen“.

const FOLLOW_MS = 2500;   // so lange nach der letzten Mausbewegung bleibt es beim Zeiger
const WANDER_MS = 15000;  // danach so lange umherfliegen, dann hinsetzen
const DISTANCE = 46;      // Abstand zum Zeiger, damit es nichts verdeckt
const MAX_SPEED = 900;    // Pixel pro Sekunde

const SVG = `<svg viewBox="-26 -30 52 70" aria-hidden="true">
  <defs><radialGradient id="ff-glow"><stop class="ff-glow-in" offset="0"/><stop class="ff-glow-out" offset="1"/></radialGradient></defs>
  <circle class="ff-glow" cy="21" r="18" fill="url(#ff-glow)"/>
  <g transform="rotate(-30 -5 2)"><ellipse class="ff-wing left" cx="-14" cy="2" rx="11" ry="6"/></g>
  <g transform="rotate(30 5 2)"><ellipse class="ff-wing right" cx="14" cy="2" rx="11" ry="6"/></g>
  <circle class="ff-light" cy="20" r="6.5"/>
  <rect class="ff-body" x="-6" y="2" width="12" height="12" rx="4"/>
  <path class="ff-line" d="M-5 -17l-4 -7M5 -17l4 -7"/>
  <circle class="ff-light" cx="-9" cy="-25" r="2.2"/><circle class="ff-light" cx="9" cy="-25" r="2.2"/>
  <rect class="ff-body" x="-10" y="-17" width="20" height="17" rx="7"/>
  <g class="ff-eyes"><circle cx="-4" cy="-9" r="3"/><circle cx="4" cy="-9" r="3"/>
    <circle class="ff-shine" cx="-3.2" cy="-10" r="1"/><circle class="ff-shine" cx="4.8" cy="-10" r="1"/></g>
  <circle class="ff-cheek" cx="-7" cy="-5" r="1.8"/><circle class="ff-cheek" cx="7" cy="-5" r="1.8"/>
  <path class="ff-line" d="M-2.5 -4.5q2.5 2 5 0"/>
</svg>`;

const clamp = (v, min, max) => Math.min(Math.max(v, min), Math.max(min, max));
const isTextField = (el) => el instanceof Element && el.matches('textarea, input:not([type=checkbox], [type=radio], [type=file])');

export function initFirefly() {
  const el = document.createElement('div');
  el.className = 'firefly';
  el.setAttribute('aria-hidden', 'true');
  el.innerHTML = SVG;
  document.body.append(el);

  const calm = matchMedia('(prefers-reduced-motion: reduce)');
  const pos = { x: innerWidth - 60, y: innerHeight - 60 };
  const speed = { x: 0, y: 0 };
  const mouse = { x: 0, y: 0 };
  let side = 1;                  // auf welcher Seite des Zeigers es schwebt
  let spot = null;               // aktuelles Ziel beim Bummeln
  let movedAt = performance.now() - FOLLOW_MS; // begrüßt beim Laden mit einer Runde
  let sitting = false;
  let frame = 0;
  let last = 0;

  const seat = () => ({ x: innerWidth - 44, y: innerHeight - 40 });

  function place(tilt = 0) {
    el.style.transform = `translate3d(${pos.x.toFixed(1)}px, ${pos.y.toFixed(1)}px, 0) translate(-50%, -50%) rotate(${tilt.toFixed(1)}deg)`;
  }

  function target(now) {
    const idle = now - movedAt;
    if (sitting || idle > FOLLOW_MS + WANDER_MS) { sitting = true; return seat(); }
    const bob = { x: Math.sin(now / 700) * 12, y: Math.sin(now / 430) * 9 };
    if (idle < FOLLOW_MS) {
      // Am Fensterrand die Seite wechseln, sonst säße es auf dem Zeiger
      if (mouse.x > innerWidth - 90) side = -1;
      else if (mouse.x < 90) side = 1;
      return { x: mouse.x + side * DISTANCE + bob.x, y: mouse.y + (mouse.y < 80 ? DISTANCE : -DISTANCE * .6) + bob.y };
    }
    if (!spot || Math.hypot(spot.x - pos.x, spot.y - pos.y) < 50) {
      spot = { x: 50 + Math.random() * (innerWidth - 100), y: 80 + Math.random() * (innerHeight - 140) };
    }
    return { x: spot.x + bob.x, y: spot.y + bob.y };
  }

  function step(now) {
    const dt = Math.min((now - last) / 1000, 1 / 30);
    last = now;
    const goal = target(now);
    const following = !sitting && now - movedAt < FOLLOW_MS;
    const pull = following ? 22 : 5;
    const drag = following ? 7 : 4.5;
    const top = following ? MAX_SPEED : 260;
    speed.x += (pull * (goal.x - pos.x) - drag * speed.x) * dt;
    speed.y += (pull * (goal.y - pos.y) - drag * speed.y) * dt;
    const v = Math.hypot(speed.x, speed.y);
    if (v > top) { speed.x *= top / v; speed.y *= top / v; }
    pos.x = clamp(pos.x + speed.x * dt, 24, innerWidth - 24);
    pos.y = clamp(pos.y + speed.y * dt, 30, innerHeight - 30);

    if (sitting && v < 4 && Math.hypot(goal.x - pos.x, goal.y - pos.y) < 2) {
      // Angekommen: Schleife anhalten, bis sich die Maus wieder bewegt
      el.classList.add('sitting');
      Object.assign(pos, goal);
      place();
      frame = 0;
      return;
    }
    place(clamp(speed.x / 18, -28, 28));
    frame = requestAnimationFrame(step);
  }

  function fly() {
    if (frame || getComputedStyle(el).display === 'none') return; // aus: tokens.css oder „Bewegung reduzieren“
    el.classList.remove('sitting');
    last = performance.now();
    frame = requestAnimationFrame(step);
  }

  function follow(e) {
    mouse.x = e.clientX;
    mouse.y = e.clientY;
    movedAt = performance.now();
    sitting = false;
    spot = null;
    fly();
  }

  function sitDown() {
    sitting = true;
    fly();
  }

  // Bei „Bewegung reduzieren“ blendet styles.css es aus, dann steht auch die Schleife
  function onCalmChange() {
    if (!calm.matches) return fly();
    cancelAnimationFrame(frame);
    frame = 0;
  }

  addEventListener('pointermove', follow, { passive: true });
  addEventListener('pointerdown', follow, { passive: true });
  addEventListener('keydown', (e) => { if (!sitting && isTextField(e.target)) sitDown(); });
  addEventListener('resize', () => { if (sitting) fly(); });
  calm.addEventListener('change', onCalmChange);

  place();
  fly();
}
