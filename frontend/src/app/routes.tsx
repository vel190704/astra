import type { RouteObject } from "react-router";
import { DashboardPage } from "../features/dashboard/DashboardPage";
import { DatasetsPage } from "../features/datasets/DatasetsPage";
import { ImagingPage } from "../features/imaging/ImagingPage";
import { ComparePage } from "../features/journal/ComparePage";
import { HistoryPage } from "../features/journal/HistoryPage";
import { JournalPage } from "../features/journal/JournalPage";
import { ObjectPage } from "../features/objects/ObjectPage";
import { SettingsPage } from "../features/settings/SettingsPage";
import { SkyExplorerPage } from "../features/sky/SkyExplorerPage";
import { StellarLabPage } from "../features/stellar-lab/StellarLabPage";
import { Layout } from "./Layout";

export const routes: RouteObject[] = [
  {
    path: "/",
    element: <Layout />,
    children: [
      { index: true, element: <DashboardPage /> },
      { path: "sky", element: <SkyExplorerPage /> },
      { path: "journal", element: <JournalPage /> },
      { path: "journal/sessions/:sessionId", element: <JournalPage /> },
      { path: "journal/history", element: <HistoryPage /> },
      { path: "journal/compare", element: <ComparePage /> },
      { path: "imaging", element: <ImagingPage /> },
      { path: "stellar-lab", element: <StellarLabPage /> },
      { path: "datasets", element: <DatasetsPage /> },
      { path: "settings", element: <SettingsPage /> },
      { path: "objects/:id", element: <ObjectPage /> },
    ],
  },
];
