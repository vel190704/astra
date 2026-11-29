export interface NavItem {
  path: string;
  label: string;
  milestone: string;
}

/** Sidebar order. `milestone` is shown on placeholder pages until the feature lands. */
export const NAV_ITEMS: readonly NavItem[] = [
  { path: "/", label: "Dashboard", milestone: "M2" },
  { path: "/sky", label: "Sky Explorer", milestone: "M3" },
  { path: "/journal", label: "Observation Journal", milestone: "M4" },
  { path: "/imaging", label: "Image Observatory", milestone: "M7" },
  { path: "/stellar-lab", label: "Stellar Lab", milestone: "M6" },
  { path: "/datasets", label: "Research Data Hub", milestone: "M5" },
  { path: "/settings", label: "Settings", milestone: "M1" },
];
