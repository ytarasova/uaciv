// Map-art extension: tile improvements (Interstates and major highways, railroads, ports, airports),
// military forts and restricted ground, wonders and protected land, and freight trade routes, each as a static layer
// drawn into the cached map (nothing animates; an idle map draws no frames), with a switch in the "Map" menu.
//
// Data: infrastructure.json, military.json, wonders.json, trade.json and animals.json (loaded eagerly by main.js right after the
// first frame; app.loadData returns the same promise). A missing file (null) leaves its layers off and their switches
// harmless. Defaults: roads, rail, ports & airports, military, wonders and wildlife on (roads, rail and hubs only from the region
// view in: see each layer's minRpx), trade routes off.
import { hasText, txt } from "../../app/text.js";
import { declares } from "../../app/edition.js";
import { createModel, motifsReady } from "./model.js";
import { makeLayers } from "./layers.js";
import { tips } from "./tips.js";

// `file`: the data file a switch draws; a switch whose file the edition does not ship is not offered.
const TOGGLES = [
  { id: "roads", file: "infrastructure", label: "Roads", icon: "t-road", def: true, title: "Interstates and major highways (Natural Earth, as map art)", layers: ["roads"] },
  { id: "rail", file: "infrastructure", label: "Railroads", icon: "t-rail", def: true, title: "Main and secondary rail lines (Natural Earth, as map art)", layers: ["rail", "metro"] },
  { id: "hubs", file: "infrastructure", label: "Ports & airports", icon: "d-harbor", def: true, title: "USACE principal ports by tonnage, FAA primary and cargo airports", layers: ["hubs"] },
  { id: "military", file: "military", label: "Military", icon: "m-army", def: true, title: "DoD installations as forts, the largest ranges as restricted ground", layers: ["forts", "restricted", "plates"] },
  { id: "wonders", file: "wonders", label: "Wonders", icon: "w-landmark", def: true, title: "Most-visited parks, top research universities and curated landmarks", layers: ["wonders", "protected", "plates"] },
  // Signature animals (animals.json): one icon per region, on suitable land, never at a record's place.
  { id: "wildlife", file: "animals", label: "Wildlife", icon: "w-park", def: true, title: "Each region's signature animal, shown for the region, not at a site", layers: ["animals"] },
  { id: "trade", file: "trade", label: "Trade routes", icon: "t-trade", def: false, title: "The 40 largest freight flows between states (FAF5 estimates)", layers: ["trade"] },
];

export function install(app) {
  // An edition rewords a switch's tooltip for its own sources (text pack "layers.toggle.<id>").
  const toggleDefs = TOGGLES.filter((t) => declares(t.file)).map((t) => (hasText(`layers.toggle.${t.id}`) ? { ...t, title: txt(`layers.toggle.${t.id}`) } : t));
  const model = createModel(app.w);
  const on = Object.fromEntries(toggleDefs.map((t) => [t.id, t.def]));
  const layers = makeLayers(model, on, { tips, app });
  for (const l of layers) app.registerStaticLayer(l);

  const addToggle = (t) => app.ui.addMapToggle({
    id: t.id, label: t.label, icon: t.icon, title: t.title, default: t.def,
    get: () => on[t.id],
    set: (v) => {
      on[t.id] = !!v;
      app.requestDraw();
    },
  });
  for (const t of toggleDefs) addToggle(t);

  const apply = (name, data) => {
    // wonders wait for the kit motifs they name, so a wonder never flashes a stand-in motif
    (name === "wonders" ? motifsReady(data) : Promise.resolve()).then(() => {
      model.setData(name, data);
      app.requestDraw();
    });
    // Infrastructure without ports: the hubs switch is for airports only (added again under the same id, in place).
    const hubs = toggleDefs.find((t) => t.id === "hubs");
    if (name === "infrastructure" && hubs && data && !(data.ports || []).length) addToggle({ ...hubs, label: "Airports", icon: "t-airport" });
  };
  for (const name of ["infrastructure", "military", "wonders", "trade", "animals"]) {
    if (app.data[name] !== undefined) apply(name, app.data[name]);
    else app.loadData(name).then((d) => apply(name, d), (err) => console.warn(`map layers: ${name} failed to load`, err));
  }

  // For debugging and the gallery: the model and switches.
  app.mapArt = { model, on, layers };
}
