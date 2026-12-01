import React, { useState } from 'react';
import { Layout, type NavRoute } from './components/Layout';
import { DashboardPage } from './pages/DashboardPage';
import { NewConsultationPage } from './pages/NewConsultationPage';
import { ConsultationReviewPage } from './pages/ConsultationReviewPage';
import { SettingsEvaluationPage } from './pages/SettingsEvaluationPage';

export function App() {
  const [route, setRoute] = useState<NavRoute>('dashboard');
  const [selectedConsultationId, setSelectedConsultationId] = useState<string | null>(null);

  const openConsultation = (id: string) => {
    setSelectedConsultationId(id);
    setRoute('review');
  };

  return (
    <Layout
      activeRoute={route}
      onNavigate={(next) => {
        setRoute(next);
      }}
    >
      {route === 'dashboard' && (
        <DashboardPage
          onNewConsultation={() => setRoute('new')}
          onOpenConsultation={openConsultation}
        />
      )}

      {route === 'new' && (
        <NewConsultationPage
          onBack={() => setRoute('dashboard')}
          onCreated={openConsultation}
        />
      )}

      {route === 'review' && selectedConsultationId && (
        <ConsultationReviewPage
          consultationId={selectedConsultationId}
          onBack={() => setRoute('dashboard')}
          onDeleted={() => {
            setSelectedConsultationId(null);
            setRoute('dashboard');
          }}
        />
      )}

      {route === 'settings' && <SettingsEvaluationPage />}
    </Layout>
  );
}

export default App;
