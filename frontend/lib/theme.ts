export const THEMES = [
  { id: "auto", name: "Auto", note: "Follows your phone", swatch: ["#F4F7FB", "#0B2350"] },
  { id: "daylight", name: "Daylight", note: "Clean and bright", swatch: ["#F4F7FB", "#0B2350"] },
  { id: "midnight", name: "Midnight", note: "Dark, easy on the eyes", swatch: ["#081733", "#F2B33D"] },
  { id: "savanna", name: "Savanna", note: "Warm earth tones", swatch: ["#FBF5EA", "#9A4A12"] },
  { id: "forest", name: "Forest", note: "Calm greens", swatch: ["#F1F7F2", "#145A36"] },
  { id: "ocean", name: "Ocean", note: "Fresh coastal blues", swatch: ["#EEF9FA", "#0B5F73"] },
  { id: "high_contrast", name: "High contrast", note: "Bright sun, low vision", swatch: ["#000000", "#FFE500"] },
] as const;

export function applyTheme(id: string) {
  const root = document.documentElement;
  if (!id || id === "auto") root.removeAttribute("data-theme");
  else root.setAttribute("data-theme", id);
  window.localStorage.setItem("zynet.theme", id || "auto");
}

/** Runs before paint (inlined in <head>) so the saved theme never flashes. */
export const themeBootScript = `try{var t=localStorage.getItem("zynet.theme");if(t&&t!=="auto")document.documentElement.setAttribute("data-theme",t);var l=localStorage.getItem("zynet.lang");if(l)document.documentElement.lang=l}catch(e){}`;
