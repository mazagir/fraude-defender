import React, { Suspense, useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import useAppLogic from "./hooks/useAppLogic";
import Sidebar from "./components/layout/Sidebar";
import AuthModal from "./components/auth/AuthModal";
import GuestBanner from "./components/auth/GuestBanner";
import ReportSuccessModal from "./components/shared/ReportSuccessModal";
import HomeView from "./components/scanner/HomeView";
import CriticalAlertModal from "./components/scanner/CriticalAlertModal";
import DashboardView from "./components/profile/DashboardView";
import CommunityView from "./components/community/CommunityView";
import DeveloperSOCView from "./components/developer/DeveloperSOCView";
import AdminConsole from "./components/admin/AdminConsole";
import ThreatIntelPanel from "./components/threat/ThreatIntelPanel";
import ErrorBoundary from "./components/shared/ErrorBoundary";
import Onboarding from "./components/onboarding/Onboarding";
import { useI18n } from "./i18n/LanguageContext";
import { decodeSharedReport } from "./utils/shareReport";
const WorldThreatMap = React.lazy(() => import("./components/WorldThreatMap"));
import useThreatIntel from "./hooks/useThreatIntel";

export default function App() {
  const { lang, setLang, t } = useI18n();
  const [sharedReport, setSharedReport] = useState(() => {
    const p = new URLSearchParams(window.location.search);
    return decodeSharedReport(p.get("r"));
  });
  const [showOnboarding, setShowOnboarding] = useState(() => !new URLSearchParams(window.location.search).get("r") && localStorage.getItem("agielshield_onboarding_done") !== "1");
  const [simpleMode, setSimpleMode] = useState(() => localStorage.getItem("agielshield_simple_mode") === "1");
  const { intel, loading: threatIntelLoading, error: threatIntelError } = useThreatIntel(25);
  const {
    token, user, activeTab, setActiveTab, reports, scanResult, setScanResult, scanHistory,
    criticalAlertResult, setCriticalAlertResult, showGuestBanner, setShowGuestBanner,
    showReportSuccessModal, setShowReportSuccessModal, authMode, setAuthMode, isDeveloperMode, setIsDeveloperMode, gamification, streak,
    reportStats,
    isSidebarOpen, setIsSidebarOpen, loading, error, isSimulatingAttack, scanType, setScanType,
    scanInput, setScanInput, emailDetails, setEmailDetails, selectedQrCase, setSelectedQrCase,
    isScanning, scanLogs, simulatedLogs, selectedReport, setSelectedReport, selectedCountry,
    setSelectedCountry, latamThreats, handleLogin, handleLogout, handleRegister,
    handleGuestLogin, handleCreateReport, handleDeleteReport, runQuickScan,
    handleTriggerAttackSimulation,
    mfaActive, mfaQrCode, mfaSecret, mfaUri, showMfaSetup, setShowMfaSetup,
    mfaVerifyCode, setMfaVerifyCode,
    mfaPartialToken,
    setupMfa, enableMfa, disableMfa, verifyMfaLogin, fetchMfaStatus,
  } = useAppLogic();

  return (
    <div className="min-h-screen bg-[#05070c] text-slate-100 font-sans relative overflow-hidden flex flex-col md:flex-row select-none">
      <AnimatePresence>
        {isSimulatingAttack && (
          <motion.div initial={{ opacity: 0 }} animate={{ opacity: 0.2 }} exit={{ opacity: 0 }} className="fixed inset-0 bg-red-600 z-50 pointer-events-none" />
        )}
      </AnimatePresence>

      <Sidebar token={token} user={user} activeTab={activeTab} setActiveTab={(tab: string) => { setActiveTab(tab); setScanResult(null); setScanInput(""); }} isSidebarOpen={isSidebarOpen} setIsSidebarOpen={setIsSidebarOpen} isDeveloperMode={isDeveloperMode} setIsDeveloperMode={setIsDeveloperMode} onLogout={handleLogout} onLoginClick={() => setAuthMode("login")} />

      <div className="flex-1 flex flex-col min-w-0 h-screen overflow-y-auto">
        <header className="h-[65px] bg-[#070911]/90 border-b border-slate-800/80 backdrop-blur-md flex items-center justify-between px-6 sticky top-0 z-40">
          <div className="flex items-center gap-3">
            <button type="button" aria-label="Abrir menú" className="md:hidden text-slate-400 hover:text-slate-200 text-xl" onClick={() => setIsSidebarOpen(true)}>☰</button>
            <div>
              <h2 className="text-sm font-extrabold text-slate-100 flex items-center gap-2 tracking-wide uppercase">
                <img src="/favicon.svg" alt="" className="w-5 h-5" /> AgielShield <span className="text-[9px] text-cyan-400 font-mono tracking-widest border border-cyan-400/30 px-1.5 py-0.2 rounded">SaaS Beta</span>
              </h2>
              <p className="text-[10px] text-slate-400 font-mono hidden sm:block">{t("app.tagline")}</p>
            </div>
          </div>
          <div className="flex items-center gap-4">
            <select aria-label="Idioma" value={lang} onChange={(e) => setLang(e.target.value as "es" | "pt")} className="text-[10px] font-bold uppercase tracking-wider border border-slate-700 rounded-lg px-2 py-1 bg-[#070911] text-slate-300 cursor-pointer"><option value="es">ES</option><option value="pt">PT</option></select>
            <button type="button" aria-pressed={simpleMode} onClick={() => { const next = !simpleMode; setSimpleMode(next); localStorage.setItem("agielshield_simple_mode", next ? "1" : "0"); }} className="text-[10px] font-bold uppercase tracking-wider border border-slate-700 rounded-lg px-2 py-1 text-slate-400 hover:text-cyan-300 cursor-pointer">{simpleMode ? t("app.simple") : t("app.technical")}</button>
            {token ? (
              <div className="flex items-center gap-3">
                <div className="text-right hidden sm:block">
                  <div className="text-xs font-bold text-slate-300">{user?.nombre}</div>
                  <div className="text-[9px] text-cyan-400 font-mono font-semibold">Reputación: {gamification.reputation} XP</div>
                </div>
                <div className="w-8 h-8 rounded-full bg-gradient-to-br from-blue-600 to-cyan-400 flex items-center justify-center text-xs font-bold font-mono border border-slate-700">{user?.nombre?.slice(0, 2)}</div>
              </div>
            ) : (
              <button onClick={() => setAuthMode("login")} className="px-4 py-1.5 bg-gradient-to-r from-blue-600 to-emerald-500 hover:from-blue-500 hover:to-emerald-400 text-slate-950 font-bold text-xs rounded-xl shadow-md transition-all cursor-pointer">{t("app.access")}</button>
            )}
            {isDeveloperMode && (
              <button onClick={handleTriggerAttackSimulation} className="text-[9px] font-bold uppercase tracking-wider bg-red-950/40 border border-red-500/30 hover:bg-red-900/20 text-red-400 px-3 py-1 rounded-xl transition-colors cursor-pointer">Simular Ataque</button>
            )}
          </div>
        </header>

        <main id="main-content" tabIndex={-1} className="p-5 md:p-8 flex-grow">
          {sharedReport && (
            <div className="max-w-6xl mx-auto mb-4 rounded-xl border border-cyan-500/30 bg-cyan-500/10 px-4 py-3 text-xs text-cyan-200 flex items-center justify-between gap-3">
              <span>Reporte compartido (solo lectura)</span>
              <button type="button" className="underline cursor-pointer" onClick={() => { window.history.replaceState({}, "", window.location.pathname); setSharedReport(null); }}>Cerrar</button>
            </div>
          )}
          <div className="max-w-6xl mx-auto w-full h-full">
            {activeTab === "home" && (
              <motion.div key="home" initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.2 }}>
                <div className="space-y-6">
                  <div className="grid grid-cols-1 lg:grid-cols-5 gap-6">
                    <div className="lg:col-span-3 space-y-6">
                      <HomeView scanType={sharedReport?.scanType ?? scanType} setScanType={setScanType} scanInput={scanInput} setScanInput={setScanInput} emailDetails={emailDetails} setEmailDetails={setEmailDetails} selectedQrCase={selectedQrCase} setSelectedQrCase={setSelectedQrCase} isScanning={isScanning} scanLogs={scanLogs} scanResult={sharedReport?.result ?? scanResult} setScanResult={setScanResult} runQuickScan={runQuickScan} onRegisterPrompt={() => setAuthMode("register")} token={token} simpleMode={simpleMode} />
                    </div>
                    <div className="lg:col-span-2 space-y-6">
                      <Suspense fallback={<div className="h-[320px] bg-[#070911] border border-slate-800/80 rounded-2xl flex items-center justify-center text-xs text-slate-400">Cargando mapa...</div>}>
                        <ErrorBoundary variant="inline">
                          <WorldThreatMap />
                        </ErrorBoundary>
                      </Suspense>
                    </div>
                  </div>
                  <ThreatIntelPanel intel={intel} loading={threatIntelLoading} error={threatIntelError} />
                </div>
              </motion.div>
            )}
            {activeTab === "dashboard" && (
              <motion.div key="dashboard" initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.2 }}>
                <DashboardView token={token} user={user} reports={reports} scanHistory={scanHistory} userReputation={gamification.reputation} userLevel={gamification.level} unlockedBadges={gamification.badges} setAuthMode={setAuthMode} streak={streak} reportStats={reportStats} mfaActive={mfaActive} mfaQrCode={mfaQrCode} mfaSecret={mfaSecret} mfaUri={mfaUri} showMfaSetup={showMfaSetup} setShowMfaSetup={setShowMfaSetup} mfaVerifyCode={mfaVerifyCode} setMfaVerifyCode={setMfaVerifyCode} setupMfa={setupMfa} enableMfa={enableMfa} disableMfa={disableMfa} verifyMfaLogin={verifyMfaLogin} mfaPartialToken={mfaPartialToken} />
              </motion.div>
            )}
            {activeTab === "community" && (
              <motion.div key="community" initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.2 }}>
                <CommunityView reports={reports} selectedCountry={selectedCountry} setSelectedCountry={setSelectedCountry} latamThreats={latamThreats} onCreateReport={handleCreateReport} token={token} />
              </motion.div>
            )}
            {activeTab === "developer" && isDeveloperMode && (
              <motion.div key="developer" initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.2 }}>
                <DeveloperSOCView reports={reports} simulatedLogs={simulatedLogs} onDelete={handleDeleteReport} selectedReport={selectedReport} setSelectedReport={setSelectedReport} onSimulateAttack={handleTriggerAttackSimulation} isSimulating={isSimulatingAttack} token={token} />
              </motion.div>
            )}
            {activeTab === "admin" && (user?.rol === "admin" || user?.rol === "super_admin") && (
              <motion.div key="admin" initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.2 }}>
                <AdminConsole token={token!} adminEmail={user?.email || ""} onLogout={handleLogout} />
              </motion.div>
            )}
          </div>
        </main>
      </div>

      <AnimatePresence>
        {showGuestBanner && !token && (
          <GuestBanner onRegister={() => { setShowGuestBanner(false); setAuthMode("register"); }} onDismiss={() => setShowGuestBanner(false)} />
        )}
      </AnimatePresence>

      <AnimatePresence>
        {authMode !== "guest" && authMode !== "" && (
          <AuthModal mode={authMode} setMode={setAuthMode} onClose={() => { setAuthMode(""); setShowGuestBanner(true); }} onLogin={handleLogin} onRegister={handleRegister} onGuest={handleGuestLogin} error={error} loading={loading} />
        )}
      </AnimatePresence>

      <AnimatePresence>
        {criticalAlertResult && (
          <CriticalAlertModal result={criticalAlertResult} onClose={() => setCriticalAlertResult(null)} />
        )}
      </AnimatePresence>

      <AnimatePresence>
        {showReportSuccessModal && (
          <ReportSuccessModal onRegister={() => { setShowReportSuccessModal(false); setAuthMode("register"); }} onDismiss={() => setShowReportSuccessModal(false)} />
        )}
      </AnimatePresence>
      <AnimatePresence>
        {showOnboarding && (
          <Onboarding onFinish={(preferredScan, simple) => {
            setScanType(preferredScan);
            setSimpleMode(simple);
            localStorage.setItem("agielshield_onboarding_done", "1");
            localStorage.setItem("agielshield_simple_mode", simple ? "1" : "0");
            setShowOnboarding(false);
          }} />
        )}
      </AnimatePresence>
    </div>
  );
}
