import { useEffect, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { qbrDashboardMock } from '../mockData';
import { IMS_CLIENT_OPTIONS } from '../lib/imsClients';
import { PARTNERS, partnerToSlug } from '../lib/teamGpsData';

function getEnvironmentFromQuery(value) {
  return qbrDashboardMock.header.environments.includes(value)
    ? value
    : qbrDashboardMock.header.defaultEnvironment;
}

export default function QBRDashboardPage() {
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();
  const queryEnvironment = searchParams.get('environment');
  const [selectedEnvironment, setSelectedEnvironment] = useState(() => getEnvironmentFromQuery(queryEnvironment));

  useEffect(() => {
    const nextEnvironment = getEnvironmentFromQuery(queryEnvironment);
    setSelectedEnvironment((current) => (current === nextEnvironment ? current : nextEnvironment));
  }, [queryEnvironment]);

  const handleSelectEnvironment = (environment) => {
    setSelectedEnvironment(environment);

    const nextSearchParams = new URLSearchParams(searchParams);
    if (environment === qbrDashboardMock.header.defaultEnvironment) {
      nextSearchParams.delete('environment');
    } else {
      nextSearchParams.set('environment', environment);
    }
    setSearchParams(nextSearchParams);
  };

  const handleOpenClientInsights = (partnerName) => {
    navigate(`/agents/agent-digital-qbr/partners/${partnerToSlug(partnerName)}`);
  };

  const handleOpenImsClientDashboard = (clientName) => {
    const encodedClient = encodeURIComponent(String(clientName || '').trim());
    navigate(`/agents/agent-digital-qbr/ims/dashboard?client=${encodedClient}`);
  };

  return (
    <div className="p-8 pb-20 max-w-7xl mx-auto">
      <div className="flex flex-col items-center text-center gap-4 mb-8">
        <h1 className="text-4xl font-black tracking-tight text-text-primary">{qbrDashboardMock.header.title}</h1>

        <div className="glass-panel p-1 inline-flex gap-1">
          {qbrDashboardMock.header.environments.map((environment) => {
            const isActive = selectedEnvironment === environment;

            return (
              <button
                key={environment}
                type="button"
                onClick={() => handleSelectEnvironment(environment)}
                className={`px-5 py-2 rounded-md text-sm font-semibold transition-colors ${
                  isActive
                    ? 'bg-brand text-primary-foreground'
                    : 'text-text-secondary hover:text-text-primary hover:bg-white/5'
                }`}
              >
                {environment}
              </button>
            );
          })}
        </div>
      </div>

      {selectedEnvironment === 'MDE' ? (
        <section className="max-w-5xl mx-auto">
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
            {PARTNERS.map((partnerName) => (
              <div
                key={partnerName}
                className="glass-panel p-5 cursor-pointer hover:border-brand/40 transition-colors flex items-center justify-center min-h-[100px]"
                onClick={() => handleOpenClientInsights(partnerName)}
                onKeyDown={(event) => {
                  if (event.key === 'Enter' || event.key === ' ') {
                    event.preventDefault();
                    handleOpenClientInsights(partnerName);
                  }
                }}
                role="button"
                tabIndex={0}
              >
                <h3 className="text-xl font-semibold text-text-primary text-center">{partnerName}</h3>
              </div>
            ))}
          </div>
        </section>
      ) : (
        <section className="max-w-5xl mx-auto">
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
            {IMS_CLIENT_OPTIONS.map((clientName) => (
              <div
                key={clientName}
                className="glass-panel p-5 cursor-pointer hover:border-brand/40 transition-colors flex items-center justify-center min-h-[100px]"
                onClick={() => handleOpenImsClientDashboard(clientName)}
                onKeyDown={(event) => {
                  if (event.key === 'Enter' || event.key === ' ') {
                    event.preventDefault();
                    handleOpenImsClientDashboard(clientName);
                  }
                }}
                role="button"
                tabIndex={0}
              >
                <h3 className="text-xl font-semibold text-text-primary text-center">{clientName}</h3>
              </div>
            ))}
          </div>
        </section>
      )}
    </div>
  );
}
