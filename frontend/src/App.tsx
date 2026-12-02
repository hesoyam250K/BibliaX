import { useEffect, useState } from "react";
import { AppShell } from "./components/layout/AppShell";
import type { NavSectionId } from "./components/layout/navItems";
import { useTheme } from "./hooks/useTheme";
import { useAsyncData } from "./hooks/useAsyncData";
import { apiClient } from "./services/api";
import { OverviewPage } from "./pages/OverviewPage";
import { BibleExplorerPage } from "./pages/BibleExplorerPage";
import { AnalyticsPage } from "./pages/AnalyticsPage";
import { ConnectionsPage } from "./pages/ConnectionsPage";
import { AiResearchPage } from "./pages/AiResearchPage";
import { LibraryPage } from "./pages/LibraryPage";
import type { PassageTarget } from "./types/api";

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
    </AppShell>
  );
}

export default App;
