// Fills a variant page: the card in <template id="card"> once per angle, at
// full size (1200 by 630, what the refresh publishes) and at the width a phone
// shows a link preview (about 500 px), inside a plain message bubble.
// Screenshots of the real 3D view, taken on 2026-12-04 from a real
// satellite run, sit in ../img/.

const ANGLES = [
  {
    file: "south-southeast",
    name: "From the south-southeast",
    note: "Where the page opens: the Marble Mountain side, Monitor Ridge and the Worm Flows facing you.",
  },
];

const CARD_WIDTH = 1200;
const CARD_HEIGHT = 630;
const PREVIEW_WIDTH = 500;

function cardFor(template, file) {
  const card = template.content.firstElementChild.cloneNode(true);
  for (const img of card.querySelectorAll("[data-mountain]")) {
    img.src = `img/${file}.webp`;
    img.alt = "";
  }
  return card;
}

function preview(card) {
  const scale = PREVIEW_WIDTH / CARD_WIDTH;
  const frame = document.createElement("div");
  frame.className = "overflow-hidden";
  frame.style.width = `${PREVIEW_WIDTH}px`;
  frame.style.height = `${CARD_HEIGHT * scale}px`;
  card.style.transform = `scale(${scale})`;
  card.style.transformOrigin = "top left";
  frame.append(card);
  const bubble = document.createElement("div");
  bubble.className = "w-[500px] overflow-hidden rounded-[18px] bg-[#e9e9eb] text-[#1c1c1e]";
  bubble.innerHTML = `
    <div data-frame></div>
    <div class="px-3.5 py-2.5 font-sans">
      <p class="text-[15px] font-semibold leading-tight">Mount St. Helens snow and weather</p>
      <p class="text-[13px] text-[#6c6c70]">msh-weather.nodecreek.com</p>
    </div>`;
  bubble.querySelector("[data-frame]").replaceWith(frame);
  return bubble;
}

const template = document.getElementById("card");
const rows = document.getElementById("angles");
for (const angle of ANGLES) {
  const section = document.createElement("section");
  section.className = "mb-16";
  section.innerHTML = `
    <h2 class="text-xl font-semibold">${angle.name}</h2>
    <p class="mb-4 text-slate-600">${angle.note}</p>
    <div class="flex flex-col gap-6">
      <div data-full class="w-[1200px] shadow-[0_0_0_1px_rgb(0_0_0/0.12)]"></div>
      <div>
        <p class="mb-2 text-sm text-slate-600">As a phone shows the preview, about 500 px wide:</p>
        <div data-small></div>
      </div>
    </div>`;
  const full = cardFor(template, angle.file);
  full.style.width = `${CARD_WIDTH}px`;
  full.style.height = `${CARD_HEIGHT}px`;
  section.querySelector("[data-full]").append(full);
  const small = cardFor(template, angle.file);
  small.style.width = `${CARD_WIDTH}px`;
  small.style.height = `${CARD_HEIGHT}px`;
  section.querySelector("[data-small]").append(preview(small));
  rows.append(section);
}
