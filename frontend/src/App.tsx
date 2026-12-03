import { lazy, Suspense, useEffect, useState } from "react";
import { AppShell } from "./components/layout/AppShell";
import type { NavSectionId } from "./components/layout/navItems";
import { Skeleton } from "./components/common/Skeleton";
import { useTheme } from "./hooks/useTheme";
import { useAsyncData } from "./hooks/useAsyncData";
import { apiClient } from "./services/api";
import type { PassageTarget } from "./types/api";

const OverviewPage = lazy(() =>
  import("./pages/OverviewPage").then((m) => ({ default: m.OverviewPage }))
);
const BibleExplorerPage = lazy(() =>
  import("./pages/BibleExplorerPage").then((m) => ({
    default: m.BibleExplorerPage,
  }))
);
const AnalyticsPage = lazy(() =>
  import("./pages/AnalyticsPage").then((m) => ({ default: m.AnalyticsPage }))
);
const ConnectionsPage = lazy(() =>
  import("./pages/ConnectionsPage").then((m) => ({ default: m.ConnectionsPage }))
);
const AiResearchPage = lazy(() =>
  import("./pages/AiResearchPage").then((m) => ({ default: m.AiResearchPage }))
);
const LibraryPage = lazy(() =>
  import("./pages/LibraryPage").then((m) => ({ default: m.LibraryPage }))
);

function PageFallback() {
  return (
    <div className="space-y-4 py-4">
      <Skeleton className="h-24 w-full" />
      <Skeleton className="h-64 w-full" />
    </div>
  );
}

export function App() {
  const { theme, toggleTheme } = useTheme();
  const [activeSection, setActiveSection] = useState<NavSectionId>("overview");
  const [selectedEdition, setSelectedEdition] = useState<string>("WEB");
  const [explorerTarget, setExplorerTarget] = useState<PassageTarget | null>(null);

  const healthState = useAsyncData((signal) => apiClient.getHealth(signal), []);
  const editionsState = useAsyncData(
    (signal) => apiClient.getEditions({ limit: 50 }, signal),
    []
  );

  const editions = editionsState.data?.items ?? [];

  useEffect(() => {
    if (editions.length > 0 && !editions.some((e) => e.code === selectedEdition)) {
      setSelectedEdition(editions[0].code);
    }
  }, [editions, selectedEdition]);

  const handleOpenPassageInExplorer = (target: PassageTarget) => {
    if (target.editionCode && target.editionCode !== selectedEdition) {
      setSelectedEdition(target.editionCode);
    }
    setExplorerTarget(target);
    setActiveSection("explorer");
  };

  return (
    <AppShell
      activeSection={activeSection}
      onNavigate={setActiveSection}
      editions={editions}
      selectedEdition={selectedEdition}
      onSelectEdition={setSelectedEdition}
      health={healthState.data}
      theme={theme}
      onToggleTheme={toggleTheme}
    >
      <Suspense fallback={<PageFallback />}>
        {activeSection === "overview" && (
          <OverviewPage editionCode={selectedEdition} onNavigate={setActiveSection} />
        )}
        {activeSection === "explorer" && (
          <BibleExplorerPage
            editionCode={selectedEdition}
            targetPassage={explorerTarget}
            onClearTarget={() => setExplorerTarget(null)}
          />
        )}
        {activeSection === "analytics" && (
          <AnalyticsPage editionCode={selectedEdition} />
        )}
        {activeSection === "connections" && (
          <ConnectionsPage editionCode={selectedEdition} />
        )}
        {activeSection === "ai-research" && (
          <AiResearchPage
            editionCode={selectedEdition}
            onOpenPassage={handleOpenPassageInExplorer}
          />
        )}
        {activeSection === "library" && (
          <LibraryPage
            selectedEdition={selectedEdition}
            onSelectEdition={setSelectedEdition}
            onNavigate={setActiveSection}
          />
        )}
      </Suspense>
    </AppShell>
  );
}

export default App;
